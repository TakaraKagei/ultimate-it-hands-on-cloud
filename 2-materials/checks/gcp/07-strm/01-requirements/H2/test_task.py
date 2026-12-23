"""CG01-STRM-001-H2 のチェック内容（ストリーミングの見積もり）。"""

from helpers import load_yaml


def e():
    return load_yaml("estimate.yml")


def near(value, expect, tol):
    try:
        return abs(float(value) - expect) <= expect * tol
    except (TypeError, ValueError):
        return False


def test_1_量():
    v = e().get("volume") or {}
    assert v.get("readings_per_day") == 311040, "1日の件数：36台 × 8,640回（1日は86,400秒、10秒ごと）"
    assert v.get("readings_per_month") == 9331200, "1か月（30日）の件数"
    assert near(v.get("gb_per_month"), 1.773, 0.03), "1か月の量：件数 × 190バイト（pricing.yml の measured）"


def test_2_PubSub():
    g = e().get("month_usd") or {}
    assert near(g.get("pubsub_billed_gb"), 18.66, 0.06), "Pub/Sub は1回ごとに少なくとも1KB。送ると受け取る（push）の2回分"
    assert near(g.get("pubsub"), 0.29, 0.1), "無料の10GiB を引いて × $40／TiB"


def test_3_Cloud_Run():
    g = e().get("month_usd") or {}
    assert near(g.get("cloud_run_requests"), 2.93, 0.05), "Cloud Run のリクエスト：無料の200万回を引いて × $0.40／100万回"


def test_4_結論():
    c = e().get("conclusion") or {}
    assert c.get("fits_budget") is True, "月5,000円に収まるか"
    assert c.get("largest") == "cloud_run_requests", "一番大きいのは、Cloud Run のリクエスト（1件ずつ push で呼ぶ）"
