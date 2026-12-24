"""CG01-CAP-001-H2 のチェック内容（月の費用と、山のときに同時に処理する数を見積もる）。"""

from helpers import WORKSPACE, load, load_yaml

PRICES = WORKSPACE / "gcp" / "16-cap" / "data" / "prices.yml"


def mod():
    return load("estimate")


def prices():
    import yaml
    return yaml.safe_load(PRICES.read_text(encoding="utf-8"))


INPUTS = {"traffic": {"reservations": 1000, "views_per_reservation": 4, "lookups": 100, "cancels": 0},
          "run": {"vcpu": 1, "memory_gib": 0.5, "avg_ms": 100},
          "firestore": {"reads_per_reserve": 2, "writes_per_reserve": 2, "reads_per_view": 5, "reads_per_lookup": 1,
                        "reads_per_cancel": 2, "writes_per_cancel": 2},
          "logs": {"kb_per_request": 1}, "alert_policies": 2}


def test_1_回数():
    r = mod().requests(INPUTS["traffic"])
    assert r == {"reserve": 1000, "view": 4000, "lookup": 100, "cancel": 0}, "ルートごとの月の回数"


def test_2_項目ごとの費用():
    items = mod().cost_items(INPUTS, prices())
    n = 5100
    assert abs(items["run"] - n * (0.0000004 + 0.1 * (0.000024 + 0.5 * 0.0000025))) < 1e-4, "Cloud Run = 回数 ×（1回 + vCPU秒 + GiB秒）"
    assert abs(items["firestore"] - (22100 * 0.00000038 + 2000 * 0.00000115)) < 1e-4, "読み取り・書き込みの回数"
    assert abs(items["logs"] - n / 1024 / 1024 * 0.5) < 1e-4


def test_3_合計と予算():
    m = mod()
    p = load_yaml("proposal.yml")
    yen = m.total_yen(m.cost_items(p["estimate_inputs"], prices()), prices())
    assert 0 < yen <= p["requirements"]["non_functional"]["budget_yen_per_month"], f"見積もり（{yen}円）は予算の中"
    chosen = next(o for o in p["options"] if o["name"] == p["choice"])
    assert abs(chosen["monthly_yen"] - yen) <= max(10, yen * 0.2), "提案の費用は、見積もりの結果と合わせる"


def test_4_同時実行():
    m = mod()
    assert m.peak_concurrency(20, 120) == 3, "毎秒20件 × 0.12秒 = 2.4 → 切り上げて3"
    assert m.peak_concurrency(10, 100) == 1
