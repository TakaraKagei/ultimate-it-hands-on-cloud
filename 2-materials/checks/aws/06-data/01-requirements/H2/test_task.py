"""CA01-DATA-001-H2 のチェック内容（5年分の費用の見積もり）。"""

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
    near(c.get("s3"), (s["s3_raw_csv"] + s["s3_parquet"]) * p()["aws"]["s3_standard_gb_month"], "S3 の保存の料金（月）")


def test_2_毎月のクエリの料金():
    a, c = e()["assumptions"], e()["monthly_cost_usd"]
    n = a["analysts"] * a["workdays_per_month"] * a["queries_per_day_each"]
    mb = max(a["avg_query_mb"], p()["aws"]["athena_min_mb_per_query"])
    near(c.get("athena_queries"), n * mb / 1_000_000 * p()["aws"]["athena_per_tb_scanned"], "Athena のクエリの料金（1回10MB が最低）")


def test_3_全部読んだら():
    s, f = e()["storage_gb_5y"], e()["full_scan_5y_usd"]
    near(f.get("athena_raw_csv"), s["s3_raw_csv"] / 1000 * p()["aws"]["athena_per_tb_scanned"], "CSV を全部読む（TB は 1000GB）")
    near(f.get("athena_parquet"), s["s3_parquet"] / 1000 * p()["aws"]["athena_per_tb_scanned"], "Parquet を全部読む")


def test_4_予算に届くまで():
    f, b = e()["full_scan_5y_usd"], e()["budget"]
    usd = b["jpy_per_month"] / p()["usd_jpy"]
    near(b.get("full_scans_to_reach_budget"), usd / f["athena_raw_csv"], "1万円で、CSV の5年分の全部読みは何回")
    assert e().get("conclusion") == "guards_for_mistakes", \
        "ふつうに使って1万円に届くことはない。守るのは、間違い（全期間の SELECT *、結合の掛け算、データの増加）"
