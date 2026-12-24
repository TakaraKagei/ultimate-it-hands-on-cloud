"""CA01-CAP-001-H1 のチェック内容（RFP から要件を決め、提案する）。"""

from helpers import load_yaml


def p():
    return load_yaml("proposal.yml")


def test_1_機能の要件():
    f = p()["requirements"]["functional"]
    assert len(f) >= 4, "RFP の4つの機能（空き・予約・確認・取り消し）"
    assert all(x.get("accept") for x in f), "それぞれ、何ができたら合格かを書こう"


def test_2_数字の要件():
    nf = p()["requirements"]["non_functional"]
    want = {"capacity_per_slot": 40, "latency_p95_ms": 1000, "availability_percent": 99.5, "peak_rps": 20,
            "rpo_hours": 24, "log_retention_days": 365, "budget_yen_per_month": 5000}
    for k, v in want.items():
        assert nf.get(k) == v, f"{k} は RFP から {v}"
    assert nf.get("store_personal_data") is False, "名前・住所・電話番号は持たない"


def test_3_案と選んだ理由():
    d = p()
    opts = {o["name"]: o for o in d["options"]}
    assert len(opts) >= 2, "比べる案を2つ以上"
    assert all(o.get("monthly_yen") is not None and o.get("good") and o.get("bad") for o in opts.values()), "案ごとに費用・よいところ・気をつけること"
    chosen = opts[d["choice"]]
    assert chosen["monthly_yen"] <= d["requirements"]["non_functional"]["budget_yen_per_month"], "選んだ案は予算に収まる"
    assert d.get("why"), "なぜ選んだかを書こう"


def test_4_リスクと範囲():
    d = p()
    assert len(d["risks"]) >= 4 and all(r.get("mitigation") for r in d["risks"]), "リスクを4つ以上、それぞれ対策も"
    text = " ".join(r["risk"] + r["mitigation"] for r in d["risks"])
    assert "40" in text or "超え" in text, "枠を超えて受け付けるリスクを入れよう"
    assert any("画面" in x for x in d["out_of_scope"]), "画面は別の業者。範囲の外"
    assert d.get("schedule"), "予定も書こう"
