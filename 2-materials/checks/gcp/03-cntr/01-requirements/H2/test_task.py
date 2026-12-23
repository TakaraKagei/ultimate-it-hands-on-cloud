"""CG01-CNTR-001-H2 のチェック内容（コンテナの API の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_動かす場所を選ぶ():
    p = d().get("platform", {})
    assert p.get("service") == "cloud_run", "cloud_run（R6：OS の面倒を見ない）"
    rej = p.get("rejected", [])
    assert len(rej) >= 2 and all(r.get("reason") for r in rej), "採らなかった案を2つ以上、理由と一緒に"
    assert any("kubernetes" in str(r.get("option")).lower() or "gke" in str(r.get("option")).lower() for r in rej), \
        "Kubernetes（GKE）を採らなかった理由も書こう"


def test_2_イメージの配り方():
    i = d().get("image", {})
    assert i.get("tag") not in (None, "latest"), "タグは latest にしない（git_sha など、ひとつに決まるもの）"
    assert i.get("immutable_tags") is True, "同じタグを上書きできないようにしよう（immutable_tags）"
    assert i.get("non_root") is True and i.get("base_image_pinned_by_digest") is True, "root で動かさない・ベースをダイジェストで固定"
    assert i.get("architecture") == "amd64", "Cloud Run は linux/amd64 のイメージが要る"
    port = d().get("portability", {})
    assert port.get("store_selected_by_env") is True, "R5：置き場所を環境変数で選べるようにして、作り替えるところを小さくしよう"


def test_3_秘密():
    s = (d().get("secrets") or {}).get("qr_secret", {})
    assert s.get("in_image") is False, "R4：秘密をイメージに入れない"
    assert s.get("store") == "secret_manager", "秘密は Secret Manager に置こう"
    assert s.get("rotation"), "R4：変えるときの手順（rotation）も考えよう"


def test_4_入口で待たせない():
    r = d().get("runtime") or {}
    assert isinstance(r.get("min_instances"), int) and r["min_instances"] >= 1, "R2：最小インスタンスを1以上にして、コールドスタートを避けよう"
    assert isinstance(r.get("max_instances"), int), "max_instances で、増えすぎ（費用）を止めよう"


def test_5_権限と費用():
    assert (d().get("identity") or {}).get("service_account"), "Cloud Run には専用のサービスアカウントを"
    c = d().get("cost", {})
    assert isinstance(c.get("monthly_jpy"), (int, float)) and c["monthly_jpy"] <= 20000, "R7：monthly_jpy を数字で、2万円以内に"
