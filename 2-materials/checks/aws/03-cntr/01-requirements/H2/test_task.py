"""CA01-CNTR-001-H2 のチェック内容（コンテナの API の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_動かす場所を選ぶ():
    p = d().get("platform", {})
    assert p.get("service") in ("ecs_fargate", "app_runner"), "ecs_fargate などの、サーバーの OS を持たないもの（R6）"
    rej = p.get("rejected", [])
    assert len(rej) >= 2 and all(r.get("reason") for r in rej), "採らなかった案を2つ以上、理由と一緒に"
    assert any("kubernetes" in str(r.get("option")).lower() or "eks" in str(r.get("option")).lower() for r in rej), \
        "Kubernetes（EKS）を採らなかった理由も書こう"


def test_2_イメージの配り方():
    i = d().get("image", {})
    assert i.get("tag") not in (None, "latest"), "タグは latest にしない（git_sha など、ひとつに決まるもの）"
    assert i.get("immutable_tags") is True, "同じタグを上書きできないようにしよう（immutable_tags）"
    assert i.get("non_root") is True and i.get("base_image_pinned_by_digest") is True, "root で動かさない・ベースをダイジェストで固定"
    assert i.get("architecture") in ("arm64", "amd64"), "architecture（arm64 か amd64）を決めよう"
    port = d().get("portability", {})
    assert port.get("store_selected_by_env") is True, "R5：置き場所を環境変数で選べるようにして、作り替えるところを小さくしよう"


def test_3_秘密():
    s = (d().get("secrets") or {}).get("qr_secret", {})
    assert s.get("in_image") is False, "R4：秘密をイメージに入れない"
    assert s.get("store") == "secrets_manager", "秘密は Secrets Manager に置こう"
    assert s.get("rotation"), "R4：変えるときの手順（rotation）も考えよう"


def test_4_2つのゾーンで動かす():
    r = d().get("runtime") or {}
    assert isinstance(r.get("desired_count"), int) and r["desired_count"] >= 2, "2つ以上のタスクを、ゾーンに分けて置こう"
    if r.get("assign_public_ip"):
        assert r.get("inbound_only_from_alb") is True and r.get("reason_for_public_subnet"), \
            "公開サブネットに置くなら、ALB からだけ入れることと、その理由を書こう"


def test_5_権限と費用():
    ident = d().get("identity", {})
    assert ident.get("task_role") and ident.get("execution_role"), "タスクロール（アプリの権限）と実行ロール（取得・ログ・秘密）を分けよう"
    c = d().get("cost", {})
    assert isinstance(c.get("monthly_jpy"), (int, float)) and c["monthly_jpy"] <= 20000, "R7：monthly_jpy を数字で、2万円以内に"
