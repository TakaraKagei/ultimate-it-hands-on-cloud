"""CG01-TIER-004-H2 のチェック内容（障害試験の報告）。"""

from helpers import load_yaml


def report():
    return load_yaml("report.yml")


def tests_by_name():
    return {t.get("name"): t for t in report().get("tests", [])}


def test_1_目標を数字で書く():
    t = report().get("targets", {})
    assert t.get("availability_pct") == 99.9, "targets.availability_pct は R3 の 99.9"
    assert t.get("rpo_min") == 5, "targets.rpo_min は R4 の 5（分）"


def test_2_4つの試験をした():
    names = set(tests_by_name())
    need = {"app_hang", "db_failover", "point_in_time_restore", "rolling_update"}
    assert need <= names, f"tests に {sorted(need - names)} も入れよう"
    for name, t in tests_by_name().items():
        for key in ("action", "expected", "observed", "meets_target"):
            assert key in t, f"{name} に {key} を書こう"
        nums = [v for v in (t.get("observed") or {}).values() if isinstance(v, (int, float)) and not isinstance(v, bool)]
        assert nums, f"{name} の observed には、測った数字（秒、回数）を入れよう"


def test_3_RPOを満たしたか():
    pitr = tests_by_name().get("point_in_time_restore", {})
    obs = pitr.get("observed") or {}
    lag = obs.get("restorable_lag_sec")
    assert isinstance(lag, (int, float)), "point_in_time_restore の observed.restorable_lag_sec（戻せるようになるまでの秒数）を書こう"
    assert obs.get("orders_match") is True, "戻したデータベースの注文が一致したか（orders_match）を確かめよう"
    rpo = report()["targets"]["rpo_min"] * 60
    assert pitr.get("meets_target") == (lag <= rpo), "meets_target は、restorable_lag_sec が RPO 以内かどうかと合わせよう"


def test_4_止まった時間と判定が合っている():
    budget = report().get("targets", {}).get("outage_budget_sec")
    assert isinstance(budget, (int, float)), "targets.outage_budget_sec（1回の障害で許す秒数）を決めよう"
    for name in ("app_hang", "db_failover", "rolling_update"):
        t = tests_by_name().get(name, {})
        sec = (t.get("observed") or {}).get("outage_sec")
        assert isinstance(sec, (int, float)), f"{name} の observed.outage_sec を書こう"
        assert t.get("meets_target") == (sec <= budget), f"{name}：meets_target を、outage_sec と outage_budget_sec の比べ方に合わせよう"


def test_5_見つけた問題と対策():
    f = report().get("findings", [])
    assert len(f) >= 2, "findings（試験で見つけた問題）を2つ以上書こう"
    for x in f:
        assert x.get("issue") and x.get("risk") and x.get("action"), "findings には issue（問題）・risk（起きること）・action（対策）を書こう"


def test_6_測る側の不調を分けた():
    hang = tests_by_name().get("app_hang", {})
    obs = hang.get("observed") or {}
    assert isinstance(obs.get("repair_started_sec"), (int, float)), \
        "app_hang の observed.repair_started_sec（自動修復が作り直しを決めるまでの秒数）を書こう"
    excl = report().get("excluded", [])
    assert excl, "測る側（自分のネットワーク）の不調で失敗した区間を、excluded に分けて書こう"
    for x in excl:
        assert x.get("reason") and x.get("evidence"), "excluded には reason（理由）と evidence（根拠）を書こう"
