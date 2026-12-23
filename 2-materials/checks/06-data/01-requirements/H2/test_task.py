"""C01-DATA-001-H2 のチェック内容（5年分の費用の見積もり）。"""

from helpers import load_yaml


def e():
    return load_yaml("estimate.yml")


def p():
    return load_yaml("pricing.yml")


def near(a, b, msg):
    assert a is not None and abs(a - b) <= max(abs(b) * 0.02, 0.00005), f"{msg}（目安 {b:g}、いまは {a}）"


def test_1_保存の量と料金():
    a, s, c = e()["assumptions"], e()["storage_gb_5y"], e()["monthly_cost_usd"]
    near(s.get("s3_raw_csv"), a["csv_mb_per_year"] * a["years"] / 1000, "5年分の CSV（GB）")
    near(s.get("s3_parquet"), a["parquet_mb_per_year"] * a["years"] / 1000, "5年分の Parquet（GB）")
    near(s.get("bigquery"), a["bigquery_mb_per_year"] * a["years"] / 1000, "5年分の BigQuery の表（GB）")
    near(c.get("s3"), (s["s3_raw_csv"] + s["s3_parquet"]) * p()["aws"]["s3_standard_gb_month"], "S3 の保存の料金（月）")
    assert c.get("bigquery_storage") == 0, "BigQuery の保存は、10GiB まで無料"


def test_2_毎月のクエリの料金():
    a, c = e()["assumptions"], e()["monthly_cost_usd"]
    n = a["analysts"] * a["workdays_per_month"] * a["queries_per_day_each"]
    bq_tib = n * a["avg_query_mb_bigquery"] / 1000 / 1024
    assert bq_tib < 1 and c.get("bigquery_queries") == 0, f"BigQuery は月 {bq_tib:.2f}TiB。1TiB の無料枠の中"
    mb = max(a["avg_query_mb_athena"], p()["aws"]["athena_min_mb_per_query"])
    near(c.get("athena_queries"), n * mb / 1_000_000 * p()["aws"]["athena_per_tb_scanned"], "Athena のクエリの料金（1回10MB が最低）")


def test_3_全部読んだら():
    s, f = e()["storage_gb_5y"], e()["full_scan_5y_usd"]
    near(f.get("athena_raw_csv"), s["s3_raw_csv"] / 1000 * p()["aws"]["athena_per_tb_scanned"], "CSV を全部読む Athena（TB は 1000GB）")
    near(f.get("athena_parquet"), s["s3_parquet"] / 1000 * p()["aws"]["athena_per_tb_scanned"], "Parquet を全部読む Athena")
    near(f.get("bigquery"), s["bigquery"] / 1024 * p()["gcp"]["bigquery_query_per_tib"], "BigQuery（TiB は 1024GB）")


def test_4_予算に届くまで():
    f, b = e()["full_scan_5y_usd"], e()["budget"]
    usd = b["jpy_per_month"] / p()["usd_jpy"]
    n = b.get("full_scans_to_reach_budget") or {}
    near(n.get("athena_raw_csv"), usd / f["athena_raw_csv"], "1万円で、CSV の全部読みは何回")
    near(n.get("bigquery"), usd / f["bigquery"], "1万円で、BigQuery の全部読みは何回")
    assert e().get("conclusion") == "guards_for_mistakes", \
        "ふつうに使って1万円に届くことはない。守るのは、間違い（全期間の SELECT *、結合の掛け算、データの増加）"
