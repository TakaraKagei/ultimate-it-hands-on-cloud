"""CA01-CAP-001-H2 のチェック内容（月の費用と、山のときの同時実行数を見積もる）。"""

from helpers import WORKSPACE, load, load_yaml

PRICES = WORKSPACE / "aws" / "16-cap" / "data" / "prices.yml"


def mod():
    return load("estimate")


def prices():
    import yaml
    return yaml.safe_load(PRICES.read_text(encoding="utf-8"))


INPUTS = {"traffic": {"reservations": 1000, "views_per_reservation": 4, "lookups": 100, "cancels": 0},
          "lambda": {"memory_mb": 512, "avg_ms": 100},
          "dynamodb": {"wru_per_reserve": 4, "wru_per_cancel": 4, "rru_per_view": 1, "rru_per_lookup": 0.5},
          "logs": {"kb_per_request": 1, "retention_months": 12}, "alarms": 2}


def test_1_回数():
    r = mod().requests(INPUTS["traffic"])
    assert r == {"reserve": 1000, "view": 4000, "lookup": 100, "cancel": 0}, "ルートごとの月の回数"


def test_2_項目ごとの費用():
    items = mod().cost_items(INPUTS, prices())
    n = 5100
    assert abs(items["api"] - n * 0.00000129) < 1e-4, "API の費用 = 回数 × 単価"
    assert abs(items["lambda"] - n * (0.0000002 + 0.5 * 0.1 * 0.0000133334)) < 1e-4, "Lambda = 回数 ×（1回 + GB秒）"
    assert abs(items["dynamodb"] - (4000 * 0.000000715 + 4050 * 0.0000001425)) < 1e-4, "書き込み・読み込みのユニット"
    assert abs(items["alarms"] - 0.2) < 1e-9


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
