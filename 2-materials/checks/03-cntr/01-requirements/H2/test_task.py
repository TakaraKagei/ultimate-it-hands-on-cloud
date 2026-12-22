"""C01-CNTR-001-H2 のチェック内容（コンテナの API の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_動かす場所を選ぶ():
    p = d().get("platform", {})
    assert (p.get("gcp") or {}).get("service") == "cloud_run", "Google Cloud は cloud_run（R6：OS の面倒を見ない）"
    assert (p.get("aws") or {}).get("service") in ("ecs_fargate", "app_runner"), "AWS は ecs_fargate などの、サーバーを持たないもの"
    rej = p.get("rejected", [])
    assert len(rej) >= 2 and all(r.get("reason") for r in rej), "採らなかった案を2つ以上、理由と一緒に"
    assert any("kubernetes" in str(r.get("option")).lower() or "gke" in str(r.get("option")).lower() for r in rej), \
        "Kubernetes（GKE・EKS）を採らなかった理由も書こう"


def test_2_イメージの配り方():
    i = d().get("image", {})
    assert i.get("tag") not in (None, "latest"), "タグは latest にしない（git_sha など、ひとつに決まるもの）"
    assert i.get("immutable_tags") is True, "同じタグを上書きできないようにしよう（immutable_tags）"
    assert i.get("non_root") is True and i.get("base_image_pinned_by_digest") is True, "root で動かさない・ベースをダイジェストで固定"
    arch = i.get("architecture", {})
    assert arch.get("gcp") == "amd64", "Cloud Run は linux/amd64 のイメージが要る"


def test_3_秘密():
    s = (d().get("secrets") or {}).get("qr_secret", {})
    assert s.get("in_image") is False, "R4：秘密をイメージに入れない"
    assert s.get("gcp") == "secret_manager" and s.get("aws") == "secrets_manager", "秘密は Secret Manager・Secrets Manager に置こう"
    assert s.get("rotation"), "R4：変えるときの手順（rotation）も考えよう"


def test_4_入口で待たせない():
    cr = (d().get("runtime") or {}).get("cloud_run", {})
    assert isinstance(cr.get("min_instances"), int) and cr["min_instances"] >= 1, "R2：最小インスタンスを1以上にして、コールドスタートを避けよう"
    assert isinstance(cr.get("max_instances"), int), "max_instances で、増えすぎ（費用）を止めよう"
    ecs = (d().get("runtime") or {}).get("ecs", {})
    assert isinstance(ecs.get("desired_count"), int) and ecs["desired_count"] >= 2, "ECS は2つ以上のタスクを、ゾーンに分けて置こう"
    if ecs.get("assign_public_ip"):
        assert ecs.get("inbound_only_from_alb") is True and ecs.get("reason_for_public_subnet"), \
            "公開サブネットに置くなら、ALB からだけ入れることと、その理由を書こう"


def test_5_権限と費用():
    ident = d().get("identity", {})
    aws = ident.get("aws", {})
    assert aws.get("task_role") and aws.get("execution_role"), "ECS は、タスクロール（アプリの権限）と実行ロール（取得・ログ・秘密）を分けよう"
    assert (ident.get("gcp") or {}).get("service_account"), "Cloud Run には専用のサービスアカウントを"
    c = d().get("cost", {})
    for k in ("gcp_monthly_jpy", "aws_monthly_jpy"):
        assert isinstance(c.get(k), (int, float)) and c[k] <= 20000, f"R7：{k} を数字で、2万円以内に"
