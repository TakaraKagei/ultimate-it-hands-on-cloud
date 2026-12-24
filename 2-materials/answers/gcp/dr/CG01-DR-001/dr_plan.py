"""バックアップと災害対策の計画を確かめる（CG01-DR-001-H2）。

使い方：python dr_plan.py ../data/current.yml
"""

import sys
from datetime import date

import yaml


def qualifies(backup, scenario, primary_region):
    """そのバックアップが、その場面で使えるか。"""
    if scenario == "disaster":
        return backup["region"] != primary_region     # 同じリージョンが使えない
    if scenario == "attack":
        return bool(backup.get("immutable"))          # 管理者でも消せないものだけ
    return True                                       # 操作ミスには、どれでも使える


def worst_rpo(backups, scenario, primary_region):
    """その場面で失うかもしれない最大の分。使えるバックアップがなければ None。"""
    usable = [b["interval_minutes"] for b in backups if qualifies(b, scenario, primary_region)]
    return min(usable) if usable else None


def rto(steps):
    """手順の分の合計。"""
    return sum(s["minutes"] for s in steps)


def as_date(value):
    """YAML の日付（date）と文字列の、どちらでも受け取る。"""
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def check(plan):
    """問題を (種類, 対象) のリストで返す。"""
    req = plan["requirements"]
    primary = plan["primary_region"]
    issues = []
    for item in plan["items"]:
        for name, sc in req["scenarios"].items():
            worst = worst_rpo(item.get("backups", []), name, primary)
            if worst is None or worst > sc["rpo_minutes"]:
                issues.append(("RPO_MISS", f"{item['name']}/{name}"))
        if "keep_years" in item:
            kept = [b["retention_days"] for b in item.get("backups", []) if b.get("immutable")]
            if not kept or max(kept) < item["keep_years"] * 365:
                issues.append(("RETENTION_SHORT", item["name"]))
    runbooks = plan.get("runbooks", {})
    for name, sc in req["scenarios"].items():
        if name not in runbooks:
            issues.append(("NO_RUNBOOK", name))
        elif rto(runbooks[name]) > sc["rto_minutes"]:
            issues.append(("RTO_MISS", name))
    drills = [as_date(d["date"]) for d in plan.get("drills", [])]
    as_of = as_date(plan["as_of"])
    if not drills or (as_of - max(drills)).days > req["drill_every_days"]:
        issues.append(("NO_DRILL", "drills"))
    if sum(plan.get("cost_yen_per_month", {}).values()) > req["budget_yen_per_month"]:
        issues.append(("OVER_BUDGET", "cost"))
    return issues


def main(path):
    with open(path, encoding="utf-8") as f:
        plan = yaml.safe_load(f)
    issues = check(plan)
    for kind, target in issues:
        print(f"{kind:16} {target}")
    print(f"問題：{len(issues)}件")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "../data/current.yml"))
