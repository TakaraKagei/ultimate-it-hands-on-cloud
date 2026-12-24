"""CG01-DR-001-H1 のチェック内容（RPO・RTO から、バックアップと災害対策を設計する）。"""

from datetime import date

from helpers import load_yaml

PRIMARY = "asia-northeast1"


def plan():
    return load_yaml("dr.yml")


def usable(backups, scenario):
    if scenario == "disaster":
        return [b for b in backups if b["region"] != PRIMARY]
    if scenario == "attack":
        return [b for b in backups if b.get("immutable")]
    return backups


def test_1_どの場面でも戻せる():
    p = plan()
    assert p["primary_region"] == PRIMARY and p["dr_region"] != PRIMARY, "災害のときに使う、別のリージョンを決めよう"
    for item in p["items"]:
        for name, sc in p["requirements"]["scenarios"].items():
            ok = usable(item["backups"], name)
            assert ok, f"{item['name']} は「{name}」のときに使えるバックアップがない"
            assert min(b["interval_minutes"] for b in ok) <= sc["rpo_minutes"], f"{item['name']} は「{name}」の RPO を満たさない"


def test_2_証憑は10年消せない():
    rec = next(i for i in plan()["items"] if i["name"] == "receipts")
    kept = [b["retention_days"] for b in rec["backups"] if b.get("immutable")]
    assert kept and max(kept) >= 3650, "証憑は、消せない形で10年残そう"


def test_3_手順と練習():
    p = plan()
    for name, sc in p["requirements"]["scenarios"].items():
        steps = p["runbooks"].get(name)
        assert steps, f"「{name}」の手順がない"
        assert sum(s["minutes"] for s in steps) <= sc["rto_minutes"], f"「{name}」の手順の合計が RTO を超える"
    last = max(date.fromisoformat(str(d["date"])) for d in p["drills"])
    assert (date.fromisoformat(str(p["as_of"])) - last).days <= p["requirements"]["drill_every_days"], "戻す練習を、決めた間隔の中でしよう"


def test_4_作り方と費用():
    p = plan()
    s = p["strategy"]
    names = {o["name"] for o in s["options"]}
    assert {"backup_restore", "pilot_light", "warm_standby", "active_active"} <= names, "4つの作り方を比べよう"
    sc = p["requirements"]["scenarios"]["disaster"]
    ok = [o for o in s["options"] if o["rpo_minutes"] <= sc["rpo_minutes"] and o["rto_minutes"] <= sc["rto_minutes"]]
    best = min(ok, key=lambda o: o["cost_yen_per_month"])
    assert s["choice"] == best["name"], "要件を満たす中で、いちばん安い作り方を選ぼう"
    assert s.get("reason"), "選んだ理由を書こう"
    total = sum(p["cost_yen_per_month"].values())
    assert total <= p["requirements"]["budget_yen_per_month"], f"費用の合計 {total} 円が予算を超えている"
    assert len(p["not_doing"]) >= 2, "しないことと理由を書こう"
