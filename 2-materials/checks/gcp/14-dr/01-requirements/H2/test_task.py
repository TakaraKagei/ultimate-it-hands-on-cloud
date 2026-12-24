"""CG01-DR-001-H2 のチェック内容（計画の問題を、プログラムで見つける）。"""

import copy

from helpers import WORKSPACE, load

PRIMARY = "asia-northeast1"
BASE = {
    "as_of": "2027-11-25",
    "primary_region": PRIMARY,
    "requirements": {"scenarios": {"mistake": {"rpo_minutes": 5, "rto_minutes": 120},
                                   "disaster": {"rpo_minutes": 1440, "rto_minutes": 480}},
                     "drill_every_days": 183, "budget_yen_per_month": 1000},
    "items": [{"name": "db", "backups": [
        {"name": "pitr", "interval_minutes": 5, "retention_days": 7, "region": PRIMARY, "immutable": False},
        {"name": "copy", "interval_minutes": 1440, "retention_days": 30, "region": "other", "immutable": True}]}],
    "runbooks": {"mistake": [{"step": "a", "minutes": 60}], "disaster": [{"step": "b", "minutes": 300}]},
    "drills": [{"date": "2027-10-01"}],
    "cost_yen_per_month": {"x": 500},
}


def mod():
    return load("dr_plan")


def plan(**change):
    p = copy.deepcopy(BASE)
    p.update(change)
    return p


def test_1_問題がなければ空():
    assert mod().check(plan()) == [], "要件を満たす計画では、問題は0件"


def test_2_場面ごとに使えるバックアップ():
    d = mod()
    same = [{"name": "pitr", "interval_minutes": 5, "retention_days": 7, "region": PRIMARY, "immutable": True}]
    assert d.worst_rpo(same, "disaster", PRIMARY) is None, "同じリージョンのバックアップは、災害のときに使えない"
    assert d.worst_rpo(same, "mistake", PRIMARY) == 5
    p = plan(items=[{"name": "db", "backups": same}])
    assert ("RPO_MISS", "db/disaster") in d.check(p), "別のリージョンにないなら RPO_MISS（db/disaster）"


def test_3_手順と練習と費用():
    d = mod()
    p = plan(runbooks={"mistake": [{"step": "a", "minutes": 100}, {"step": "b", "minutes": 30}]})
    out = d.check(p)
    assert ("RTO_MISS", "mistake") in out and ("NO_RUNBOOK", "disaster") in out, "手順の合計と、手順がない場面"
    assert ("NO_DRILL", "drills") in d.check(plan(drills=[{"date": "2027-01-01"}])), "練習が古すぎる"
    assert ("OVER_BUDGET", "cost") in d.check(plan(cost_yen_per_month={"x": 800, "y": 300})), "予算を超える"


def test_4_いまの計画():
    import yaml
    with open(WORKSPACE / "gcp" / "14-dr" / "data" / "current.yml", encoding="utf-8") as f:
        cur = yaml.safe_load(f)
    out = mod().check(cur)
    kinds = sorted({k for k, _ in out})
    assert kinds == ["NO_DRILL", "NO_RUNBOOK", "RETENTION_SHORT", "RPO_MISS", "RTO_MISS"], f"見つかった種類：{kinds}"
    assert len(out) == 11, f"いまの計画の問題は11件のはず（{len(out)}件）"
