"""CG01-DATA-001-H2 のチェック内容（5年分の費用の見積もり）。"""

from helpers import load_yaml


def e():
    return load_yaml("estimate.yml")


def p():
    return load_yaml("pricing.yml")


def near(a, b, msg):
    assert a is not None and abs(a - b) <= max(abs(b) * 0.02, 0.00005), f"{msg}（目安 {b:g}、いまは {a}）"


def test_1_保存の量と料金():
    a, s, c = e()["assumptions"], e()["storage_gb_5y"], e()["monthly_cost_usd"]
    near(s.get("gcs_raw_csv"), a["csv_mb_per_year"] * a["years"] / 1000, "5年分の CSV（GB）")
    near(s.get("bigquery"), a["bigquery_mb_per_year"] * a["years"] / 1000, "5年分の BigQuery の表（GB）")
    near(c.get("gcs"), s["gcs_raw_csv"] * p()["gcp"]["gcs_standard_gb_month"], "Cloud Storage の保存の料金（月）")
    assert c.get("bigquery_storage") == 0, "BigQuery の保存は、10GiB まで無料"


def test_2_毎月のクエリの料金():
    a, m, c = e()["assumptions"], e().get("monthly") or {}, e()["monthly_cost_usd"]
    n = a["analysts"] * a["workdays_per_month"] * a["queries_per_day_each"]
    assert m.get("queries") == n, "月のクエリの回数 ＝ 人数 × 日数 × 1日の回数"
    near(m.get("query_tib"), n * a["avg_query_mb"] / 1000 / 1024, "月に読む量（TiB は 1024GB）")
    assert m["query_tib"] < 1 and c.get("bigquery_queries") == 0, "月1TiB の無料枠の中なので 0"


def test_3_全部読んだら():
    s, f = e()["storage_gb_5y"], e()["full_scan_5y_usd"]
    near(f.get("bigquery"), s["bigquery"] / 1024 * p()["gcp"]["bigquery_query_per_tib"], "BigQuery（TiB は 1024GB）")


def test_4_予算に届くまで():
    f, b = e()["full_scan_5y_usd"], e()["budget"]
    usd = b["jpy_per_month"] / p()["usd_jpy"]
    near(b.get("full_scans_to_reach_budget"), usd / f["bigquery"], "1万円で、5年分の全部読みは何回")
    assert e().get("conclusion") == "guards_for_mistakes", \
        "ふつうに使って1万円に届くことはない。守るのは、間違い（全期間の SELECT *、結合の掛け算、データの増加）"
