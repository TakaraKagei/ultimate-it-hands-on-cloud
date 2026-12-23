"""CA01-CNTR-002-H1 のチェック内容（ECS on Fargate を Terraform で書く）。"""

import json
import re

from helpers import TARGET, Terraform, block


def tf():
    return Terraform(TARGET / "infra")


def container(t):
    td = t.resource("aws_ecs_task_definition")
    raw = td.get("container_definitions")
    assert raw, "aws_ecs_task_definition に container_definitions を書こう（jsonencode）"
    text = json.dumps(raw, ensure_ascii=False) if not isinstance(raw, str) else raw
    return td, text


def test_1_イメージの置き場所():
    t = tf()
    repo = t.resource("aws_ecr_repository")
    assert repo.get("image_tag_mutability") in ("IMMUTABLE", "IMMUTABLE_WITH_EXCLUSION"), "image_tag_mutability = \"IMMUTABLE\"（同じタグの上書きを禁止）"
    assert block(repo, "image_scanning_configuration").get("scan_on_push") is True, "scan_on_push = true（置いたときに脆弱性を調べる）"
    assert t.resources("aws_ecr_lifecycle_policy"), "ライフサイクルポリシーで、古いイメージを消そう（置いておくだけで料金がかかる）"
    v = t.variables().get("image_tag")
    v = v[0] if isinstance(v, list) else (v or {})
    assert v and "default" not in v, "image_tag は変数にし、既定の値を持たせない（毎回、意図したタグを渡す）"
    assert "validation" in v, "image_tag に latest を渡せないように、validation を書こう"


def test_2_タスク定義():
    t = tf()
    td, text = container(t)
    assert td.get("network_mode") == "awsvpc" and "FARGATE" in td.get("requires_compatibilities", []), "Fargate は network_mode = \"awsvpc\""
    assert block(td, "runtime_platform").get("cpu_architecture") == "ARM64", "手元で作った arm64 のイメージを動かすので、cpu_architecture = \"ARM64\""
    assert re.search(r'"?secrets"?\s*[:=]', text) and "QR_SECRET" in text and "valueFrom" in text, \
        "QR_SECRET は secrets（valueFrom）で、Secrets Manager から渡そう"
    env_part = re.search(r'"?environment"?\s*[:=]\s*\[(.*?)\]', text, re.S)
    assert not env_part or "QR_SECRET" not in env_part.group(1), "QR_SECRET を environment（平文）に書かない"
    assert re.search(r'"?readonlyRootFilesystem"?\s*[:=]\s*true', text, re.I), \
        "readonlyRootFilesystem = true で、コンテナの中のファイルを書き換えられないようにしよう"
    assert "awslogs" in text, "ログは awslogs で CloudWatch Logs に送ろう（R8）"
    lg = t.resource("aws_cloudwatch_log_group")
    assert isinstance(lg.get("retention_in_days"), int), "ロググループに retention_in_days を決めよう（ずっと残すと料金がかかる）"


def test_3_2つのロールを分ける():
    t = tf()
    td = t.resource("aws_ecs_task_definition")
    ex, task = str(td.get("execution_role_arn")), str(td.get("task_role_arn"))
    assert ex and task and ex != task, "実行ロール（execution_role_arn）とタスクロール（task_role_arn）を別のロールにしよう"
    docs = t.data("aws_iam_policy_document")
    stmts = [s for d in docs.values() for s in d.get("statement", [])]
    for s in stmts:
        assert "*" not in s.get("actions", []) and s.get("resources") != ["*"] or "sts:AssumeRole" in s.get("actions", []), \
            "権限の Action と Resource に * を使わない"
    dyn = [s for s in stmts if any(a.startswith("dynamodb:") for a in s.get("actions", []))]
    assert dyn and "aws_dynamodb_table" in str(dyn[0].get("resources")), "DynamoDB の権限は、そのテーブルだけに"
    assert not any("dynamodb:*" in s.get("actions", []) or "dynamodb:DeleteTable" in s.get("actions", []) for s in dyn), "アプリに要る操作（PutItem・Query）だけにしよう"


def test_4_入口と出口():
    t = tf()
    svc = t.resource("aws_ecs_service")
    nc = block(svc, "network_configuration")
    assert "aws_security_group.task" in str(nc.get("security_groups")) or nc.get("security_groups"), "タスクにセキュリティグループを付けよう"
    ingress = t.resources("aws_vpc_security_group_ingress_rule")
    for name, r in ingress.items():
        if "task" in str(r.get("security_group_id")):
            assert r.get("referenced_security_group_id") and not r.get("cidr_ipv4"), "タスクへの入口は、ALB のセキュリティグループからだけ"
    egress = [r for r in t.resources("aws_vpc_security_group_egress_rule").values() if "task" in str(r.get("security_group_id"))]
    assert egress and all(r.get("ip_protocol") != "-1" for r in egress), "タスクの出口を全部許可にしない（443 だけなど）"
    gw = [e for e in t.resources("aws_vpc_endpoint").values() if e.get("vpc_endpoint_type") == "Gateway"]
    assert gw and "dynamodb" in str(gw[0].get("service_name")), "DynamoDB へは、無料のゲートウェイ型のエンドポイントを通そう"
    tg = t.resource("aws_lb_target_group")
    assert tg.get("target_type") == "ip", "Fargate のタスクは、target_type = \"ip\" で登録する"
    assert block(tg, "health_check").get("path") == "/health", "ヘルスチェックは /health（/healthz は Cloud Run が予約している）"


def test_5_安全に入れ替える():
    t = tf()
    svc = t.resource("aws_ecs_service")
    cb = block(svc, "deployment_circuit_breaker")
    assert cb.get("enable") is True and cb.get("rollback") is True, "deployment_circuit_breaker で、失敗したら前のタスク定義に戻そう"
    assert svc.get("deployment_minimum_healthy_percent") == 100, "deployment_minimum_healthy_percent = 100（入れ替えのあいだも台数を減らさない）"
    dc = svc.get("desired_count")
    v = t.variables().get("desired_count")
    v = v[0] if isinstance(v, list) else (v or {})
    assert (isinstance(dc, int) and dc >= 2) or (v.get("default", 0) >= 2), "desired_count は2以上（2つのゾーン）"
    assert "aws_subnet" in str(block(svc, "network_configuration").get("subnets")), "タスクを置くサブネットを、2つのゾーンから選ぼう"


def test_6_秘密と印():
    t = tf()
    ver = t.resource("aws_secretsmanager_secret_version")
    assert "secret_string" not in ver and "ephemeral." in str(ver.get("secret_string_wo")), \
        "秘密の値は secret_string_wo に ephemeral の値を渡し、状態ファイルに残さない"
    p = t.providers("aws")[0]
    assert (block(p, "default_tags").get("tags") or {}).get("project") == "uitho-cloud", "default_tags で project = \"uitho-cloud\""
    assert t.backend().get("s3", {}).get("use_lockfile") is True, "S3 の backend で use_lockfile = true"
    for f in (TARGET / "infra").glob("*.tf"):
        assert not re.search(r"\b\d{12}\b", f.read_text(encoding="utf-8")), f"{f.name} にアカウントIDを書かない"
