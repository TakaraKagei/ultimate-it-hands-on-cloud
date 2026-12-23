"""CA01-EVNT-001-H2 のチェック内容（費用とピークの見積もり）。"""

from helpers import load_yaml


def e():
    return load_yaml("estimate.yml")


def p():
    return load_yaml("pricing.yml")


def near(a, b, msg):
    assert a is not None and abs(a - b) <= max(abs(b) * 0.02, 0.01), f"{msg}（目安 {b:g}、いまは {a}）"


def test_1_保存の量():
    a, s = e()["assumptions"], e()["storage_gb"]
    near(s.get("originals_30_days"), a["photos_per_month"] * a["original_mb"] / 1000, "30日分の原本（GB）＝ 枚数 × 4MB")
    near(s.get("originals_7_days"), a["photos_per_month"] / 30 * 7 * a["original_mb"] / 1000, "7日分の原本（GB）")
    near(s.get("outputs_first_month"), a["photos_per_month"] * a["outputs_mb"] / 1000, "1か月目の出力（GB）")


def test_2_費用():
    a, s, c, pr = e()["assumptions"], e()["storage_gb"], e()["cost_usd"], p()["aws"]
    near(c.get("s3_originals_30_days"), s["originals_30_days"] * pr["s3_standard_gb_month"], "原本30日分の保存の料金")
    near(c.get("s3_put"), a["photos_per_month"] * 3 / 1000 * pr["s3_put_per_1000"], "PUT は原本1回と出力2回で、1枚3回")
    gbs = a["photos_per_month"] * a["lambda_seconds_per_photo"] * a["lambda_memory_gb"]
    assert gbs < pr["lambda_free_per_month"]["gb_seconds"], "前提が変わっている"
    assert c.get("lambda") == 0, f"Lambda は {gbs:,.0f} GB秒で、無料枠（40万GB秒）の中"


def test_3_合計と選択():
    c, t, rate = e()["cost_usd"], e()["total_jpy"], p()["usd_jpy"]
    common = c["s3_outputs"] + c["s3_put"] + c["s3_get"] + c["lambda"] + c["sqs"]
    near(t.get("originals_30_days"), (c["s3_originals_30_days"] + common) * rate, "原本を30日残すときの合計（円）")
    near(t.get("originals_7_days"), (c["s3_originals_7_days"] + common) * rate, "原本を7日残すときの合計（円）")
    assert e().get("choice") == "originals_7_days", "30日では5,000円（R8）を超える。費用の大半は、計算ではなく原本の保存"


def test_4_お祭りの直後():
    a, pk = e()["assumptions"], e()["peak"]
    near(pk.get("needed_concurrency"), a["peak_photos_per_sec"] * a["lambda_seconds_per_photo"], "必要な同時実行数 ＝ 毎秒の枚数 × 1枚の秒数")
    w = pk.get("with_concurrency_10") or {}
    rate = 10 / a["lambda_seconds_per_photo"]
    near(w.get("photos_per_sec"), rate, "同時実行10での処理の速さ（枚/秒）")
    backlog = (a["peak_photos_per_sec"] - rate) * a["peak_minutes"] * 60
    near(w.get("minutes_to_catch_up_after_peak"), backlog / rate / 60, "ピークのあと、溜まった分を片付けるまでの分")
    assert pk.get("action") == "request_quota_increase", "上限10では1分以内（R2）を守れない。上限の引き上げを申請しよう"
