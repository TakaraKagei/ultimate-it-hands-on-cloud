"""CG01-SVLS-001-H2 のチェック内容（受付のある月の見積もり）。"""

from helpers import load_yaml


def e():
    return load_yaml("estimate.yml")


def near(value, expected, rate=0.1):
    return value is not None and abs(float(value) - expected) <= abs(expected) * rate + 0.01


def test_1_読み取りの回数を数える():
    a = e().get("assumptions") or {}
    f = e().get("firestore") or {}
    cats, shards = a.get("categories", 2), a.get("shards_per_category", 20)
    assert f.get("reads_per_slot_view_naive") == cats * shards, "枠を1つずつ読むと、表示1回で 種目 × 枠の数 だけ読む"
    assert f.get("reads_per_slot_view_sum") == cats, "sum の集計は、1種目で1回（読んだ項目 1,000 件ごとに1回）"
    assert f.get("writes_per_entry") == 2, "申し込みの作成と、枠の更新で 2"
    views, attempts = a.get("slot_views_in_month", 560000), a.get("entry_attempts_in_month", 20000)
    assert near(f.get("monthly_reads_sum"), views * f["reads_per_slot_view_sum"] + attempts * f.get("reads_per_entry", 22)), \
        "月の読み取り＝表示 × 1回の読み取り ＋ 申し込み × 1回の読み取り"


def test_2_料金を計算する():
    a = e().get("assumptions") or {}
    c = e().get("cost_usd") or {}
    vcpu_s = a.get("api_requests_in_month", 600000) * a.get("function_avg_ms", 60) / 1000 * a.get("function_vcpu", 1)
    if vcpu_s <= 180000 and a.get("api_requests_in_month", 600000) <= 2_000_000:
        assert float(c.get("cloud_run", -1)) == 0, "Cloud Run functions は無料枠（月18万 vCPU 秒・200万回）の中なので 0"
    if a.get("users_in_month", 15000) <= 50000:
        assert float(c.get("identity_platform", -1)) == 0, "Identity Platform は、メールのログインなら月5万人まで無料"
    f = e().get("firestore") or {}
    w = f.get("monthly_writes", 40000) / 1e5 * 0.115
    assert near(c.get("firestore_sum"), f.get("monthly_reads_sum", 0) / 1e5 * 0.038 + w), "Firestore：読み取り10万回 0.038 ドル、書き込み10万回 0.115 ドル"
    assert near(c.get("firestore_naive"), f.get("monthly_reads_naive", 0) / 1e5 * 0.038 + w), "1つずつ読むときの Firestore の料金"


def test_3_読み方で費用が変わる():
    t = e().get("total_jpy") or {}
    c = e().get("cost_usd") or {}
    base = float(c.get("cloud_run", 0)) + float(c.get("identity_platform", 0))
    assert near(t.get("with_sum"), (base + float(c.get("firestore_sum", 0))) * 155), "集計で読むときの合計（ドル × 155）"
    assert near(t.get("naive"), (base + float(c.get("firestore_naive", 0))) * 155), "1つずつ読むときの合計"
    assert float(t.get("naive")) > float(t.get("with_sum")) * 10, "1つずつ読むと、10倍以上になる"
    assert e().get("choice") == "sum_aggregation", "選ぶのは sum_aggregation"
