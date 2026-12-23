"""CA01-SVLS-001-H2 のチェック内容（受付のある月の見積もり）。"""

from helpers import load_yaml


def e():
    return load_yaml("estimate.yml")


def near(value, expected, rate=0.1):
    return value is not None and abs(float(value) - expected) <= abs(expected) * rate + 0.01


def test_1_取引の書き込みは2倍():
    db = e().get("dynamodb") or {}
    assert db.get("write_units_per_entry") == 4, \
        "取引は、項目ごとに2回書く（準備と確定）。2つの項目なので、1件の申し込みで 4"
    peak = (e().get("assumptions") or {}).get("peak_entry_per_sec", 150)
    assert db.get("counter_item_peak_write_units_per_sec") == peak * 2, "種目の項目は、1件ごとに2回書かれる（毎秒の件数 × 2）"
    assert db.get("partition_limit_write_units_per_sec") == 1000, "1つのパーティションは、毎秒1,000書き込みユニットまで"
    assert db.get("hot_partition_ok") is True, "毎秒300なら、1,000の中に収まる"


def test_2_料金を計算する():
    a = e().get("assumptions") or {}
    c = e().get("cost_usd") or {}
    users = a.get("users_in_month", 15000)
    assert near(c.get("api_gateway"), a.get("api_requests_in_month", 600000) / 1e6 * 1.29), "API Gateway：百万リクエストあたり 1.29 ドル"
    assert near(c.get("cognito_lite"), max(0, users - 10000) * 0.0055), "Cognito Lite：1万人までは無料、超えた分 × 0.0055"
    assert near(c.get("cognito_essentials"), max(0, users - 10000) * 0.015), "Cognito Essentials：超えた分 × 0.015"
    gbs = a.get("api_requests_in_month", 600000) * a.get("lambda_memory_mb", 256) / 1024 * a.get("lambda_avg_ms", 60) / 1000
    if a.get("api_requests_in_month", 600000) <= 1_000_000 and gbs <= 400_000:
        assert float(c.get("lambda", -1)) == 0, "Lambda は無料枠（月100万回・40万 GB 秒）の中なので 0"


def test_3_プランで予算が変わる():
    t = e().get("total_jpy") or {}
    c = e().get("cost_usd") or {}
    base = sum(float(c.get(k, 0)) for k in ("api_gateway", "lambda", "dynamodb"))
    assert near(t.get("with_lite"), (base + float(c.get("cognito_lite", 0))) * 155), "Lite のときの合計（ドル × 155）"
    assert near(t.get("with_essentials"), (base + float(c.get("cognito_essentials", 0))) * 155), "Essentials のときの合計"
    assert float(t.get("with_essentials")) > 10000 >= float(t.get("with_lite")), "既定の Essentials だと1万円を超え、Lite なら収まる"
    assert e().get("choice") == "LITE", "選ぶのは LITE"
