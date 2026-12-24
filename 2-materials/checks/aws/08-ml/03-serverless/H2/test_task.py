"""CA01-ML-003-H2 のチェック内容（待ち時間・費用と、選んだ理由）。"""

from helpers import load_yaml


def r():
    return load_yaml("results.yml")


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_エンドポイント():
    e = r().get("endpoint") or {}
    for k in ("memory_mb", "max_concurrency", "create_sec"):
        assert num(e.get(k)), f"endpoint.{k}"


def test_2_待ち時間を測った():
    t = r().get("latency_ms") or {}
    for k in ("warm", "cold_15min", "cold_30min"):
        assert num(t.get(k)), f"latency_ms.{k}（ミリ秒）"
    assert t["cold_15min"] > t["warm"] * 3, "呼ばずに置いたあとの1回目は、続けて呼んだときより、ずっと遅いはず"


def test_3_費用を比べた():
    c = r().get("cost_month_usd") or {}
    assert num(c.get("serverless")) and num(c.get("realtime_m5_large")), "2つの出し方の、1か月の費用"
    assert 80 < c["realtime_m5_large"] < 140, "ml.m5.large は $0.149／時間 × 約730時間"
    assert c["serverless"] < 1, "1日20回・1回0.3秒なら、サーバーレスはごくわずか"


def test_4_判断():
    x = r()
    d = x.get("decision") or {}
    assert d.get("use") == "serverless", "月5,000円の予算に、ずっと置くエンドポイントは入らない"
    assert isinstance(d.get("meets_3_seconds"), bool) and d.get("reason"), "3秒以内の要望を満たすか（true/false）と理由"
    if x["latency_ms"]["cold_30min"] > 3000 or x["latency_ms"]["cold_15min"] > 3000:
        assert d["meets_3_seconds"] is False, "コールドスタートが3秒を超えたなら、満たしていない"
        assert d.get("next"), "満たさないときに、何をするか"
