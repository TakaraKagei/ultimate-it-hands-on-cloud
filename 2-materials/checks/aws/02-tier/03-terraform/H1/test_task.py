"""CA01-TIER-003-H1 のチェック内容（3層を Terraform で書く：AWS）。"""

import re

from helpers import TARGET, Terraform, block, read, ref


def tf():
    return Terraform(TARGET / "infra")


def default_of(t, value):
    r = ref(value)
    if isinstance(r, str) and r.startswith("var."):
        name = r[4:].split(".")[0]
        cfg = t.variables().get(name)
        cfg = cfg[0] if isinstance(cfg, list) else (cfg or {})
        return cfg.get("default")
    return value


def test_1_ネットワークを3層に分ける():
    t = tf()
    subnets = t.resources("aws_subnet")
    assert {"public", "app", "db"} <= set(subnets), "aws_subnet を public・app・db の3つ（名前）で書こう"
    for name, s in subnets.items():
        assert "count" in s or "for_each" in s, f"aws_subnet.{name} は count か for_each で、ゾーンごとに作ろう"
    rts = t.resources("aws_route_table")
    assert "db" in rts, "データベース用のルートテーブル（aws_route_table.db）を作ろう"
    assert not rts["db"].get("route"), "データベースのルートテーブルに、外への道（route）を書かない"
    nat = t.resource("aws_nat_gateway")
    assert nat.get("availability_mode") == "regional" or "count" in nat, \
        "NAT は、リージョナル（availability_mode = \"regional\"）か、ゾーンごとに作ろう（R3）"
    eps = [e for e in t.resources("aws_vpc_endpoint").values() if e.get("vpc_endpoint_type") == "Gateway"]
    assert eps and "s3" in str(eps[0].get("service_name")), "S3 へのゲートウェイ型のエンドポイントを置こう（無料。NAT の処理量が減る）"
    assert t.resources("aws_route_table_association"), "サブネットを、層ごとのルートテーブルに関連付けよう"


def test_2_セキュリティグループをグループでつなぐ():
    t = tf()
    ingress = t.resources("aws_vpc_security_group_ingress_rule")
    assert ingress, "aws_vpc_security_group_ingress_rule で、入口の規則を1つずつ書こう"
    for name, r in ingress.items():
        port_from, port_to = r.get("from_port"), r.get("to_port")
        if isinstance(port_from, int) and isinstance(port_to, int):
            assert not (port_from <= 22 <= port_to), f"{name}：22番（SSH）を開けない。Session Manager で入ろう"
        sg = str(r.get("security_group_id"))
        if "aws_security_group.db" in sg:
            assert r.get("referenced_security_group_id") and not r.get("cidr_ipv4"), "データベースへの許可は、アプリのグループから（IP の範囲で書かない）"
            assert port_from == 5432, "データベースは 5432 番だけ"
        if "aws_security_group.app" in sg:
            assert "aws_security_group.alb" in str(r.get("referenced_security_group_id")), "アプリへの入口は、ロードバランサーのグループからだけ"
    assert any("aws_security_group.db" in str(r.get("security_group_id")) for r in ingress.values()), "データベースのグループに、アプリからの規則を書こう"


def test_3_データベースを守る():
    t = tf()
    db = t.resource("aws_db_instance")
    assert db.get("manage_master_user_password") is True, "manage_master_user_password = true。パスワードを Terraform に書かない"
    assert "password" not in db, "password を書かない（状態ファイルにも残る）"
    assert db.get("storage_encrypted") is True, "storage_encrypted = true"
    assert db.get("publicly_accessible") is False, "R5：publicly_accessible = false"
    assert default_of(t, db.get("multi_az")) is True, "R3：multi_az を true（変数なら既定を true）に"
    assert isinstance(db.get("backup_retention_period"), int) and db["backup_retention_period"] >= 1, "R4：backup_retention_period を1日以上に（ポイントインタイムリカバリに要る）"
    assert "aws_db_subnet_group" in str(db.get("db_subnet_group_name")), "データベースのサブネットグループ（db サブネット）に置こう"


def test_4_サーバーは鍵なし__IMDSv2__最小権限():
    t = tf()
    lt = t.resource("aws_launch_template")
    assert "key_name" not in lt, "key_name（SSH の鍵）を付けない（R7）"
    assert block(lt, "metadata_options").get("http_tokens") == "required", "metadata_options の http_tokens = \"required\"（IMDSv2 だけ）"
    ebs = block(block(lt, "block_device_mappings"), "ebs")
    assert ebs.get("encrypted") is True, "ディスクを暗号化しよう"
    att = [a.get("policy_arn") for a in t.resources("aws_iam_role_policy_attachment").values()]
    assert any("AmazonSSMManagedInstanceCore" in str(a) for a in att), "Session Manager のために AmazonSSMManagedInstanceCore を付けよう"
    docs = t.data("aws_iam_policy_document")
    secret_stmts = [s for d in docs.values() for s in d.get("statement", []) if "secretsmanager:GetSecretValue" in s.get("actions", [])]
    assert secret_stmts, "Secrets Manager の秘密を読む権限を書こう"
    for s in secret_stmts:
        assert s.get("resources") != ["*"] and "master_user_secret" in str(s.get("resources")), "読める秘密は、データベースのパスワードの秘密だけに"


def test_5_台数を保つ仕組み():
    t = tf()
    asg = t.resource("aws_autoscaling_group")
    assert asg.get("health_check_type") == "ELB", "health_check_type = \"ELB\"（ロードバランサーで落ちたら入れ替える）"
    assert "aws_subnet.app" in str(asg.get("vpc_zone_identifier")), "Auto Scaling グループは、アプリのサブネットに置こう"
    mn = default_of(t, asg.get("min_size"))
    if isinstance(mn, dict):
        mn = mn.get("min")
    assert mn is None or (isinstance(mn, int) and mn >= 2), "最小は2台以上（ゾーンごとに1台）"
    tg = t.resource("aws_lb_target_group")
    assert block(tg, "health_check").get("path") == "/health", "ヘルスチェックは /health（データベースまで確かめる）"
    assert "aws_subnet.public" in str(t.resource("aws_lb").get("subnets")), "ロードバランサーは公開サブネットに置こう"
    sched = t.resources("aws_autoscaling_schedule")
    assert sched, "夕方の山の前に、予定されたスケーリング（aws_autoscaling_schedule）で台数を増やそう"
    for s in sched.values():
        assert s.get("time_zone") == "Asia/Tokyo", "予定は time_zone = \"Asia/Tokyo\" で書こう"
    lc = block(asg, "lifecycle")
    assert "desired_capacity" in str(lc.get("ignore_changes")), "予定で変わる台数を、Terraform が戻さないように ignore_changes = [desired_capacity]"


def test_6_状態ファイルと印とID():
    t = tf()
    b = t.backend().get("s3", {})
    assert b.get("use_lockfile") is True, "S3 の backend で use_lockfile = true"
    p = t.providers("aws")[0]
    assert (block(p, "default_tags").get("tags") or {}).get("project") == "uitho-cloud", "default_tags で project = \"uitho-cloud\""
    for f in list((TARGET / "infra").glob("*.tf")) + list((TARGET / "infra").glob("*.tftpl")):
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"\b\d{12}\b", text), f"{f.name} にアカウントIDを書かない"
    ud = read("infra/user_data.sh.tftpl")
    assert "secretsmanager get-secret-value" in ud, "user_data で、パスワードを Secrets Manager から読もう"
    assert "DB_SSLMODE=verify-full" in ud, "データベースへの接続は、証明書まで確かめる（DB_SSLMODE=verify-full）"
