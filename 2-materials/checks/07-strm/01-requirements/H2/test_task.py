"""C01-STRM-001-H2 のチェック内容（ストリーミングの見積もり）。"""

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


def test_2_AWS():
    a = e().get("aws_month_usd") or {}
    assert near(a.get("kinesis_shard_hours"), 14.04, 0.03), "シャード1本 × 720時間 × $0.0195"
    assert near(a.get("firehose_billed_gb"), 46.656, 0.06), \
        "Firehose は1件ごとに5KB に切り上げる：9,331,200件 × 5KB（190バイトのままで計算していないか）"
    assert near(a.get("firehose_ingest"), 1.68, 0.06), "切り上げた量 × $0.036"
    assert near(a.get("dynamic_partitioning_objects"), 0.28, 0.1), \
        "ファイルの数：12棟 × 900秒ごと × 30日 ＝ 34,560個（$0.008／1,000個）"


def test_3_GoogleCloud():
    g = e().get("gcp_month_usd") or {}
    assert near(g.get("pubsub_billed_gb"), 18.66, 0.06), "Pub/Sub は1回ごとに少なくとも1KB。送ると受け取る（push）の2回分"
    assert near(g.get("cloud_run_requests"), 2.93, 0.05), "Cloud Run のリクエスト：無料の200万回を引いて × $0.40／100万回"


def test_4_結論():
    c = e().get("conclusion") or {}
    assert c.get("fits_budget") is True, "月5,000円に収まるか"
    assert c.get("largest_aws") == "kinesis_shard_hours", "AWS で一番大きいのは、シャードの時間代"
    assert c.get("largest_gcp") == "cloud_run_requests", "Google Cloud で一番大きいのは、Cloud Run のリクエスト（1件ずつ push で呼ぶ）"
