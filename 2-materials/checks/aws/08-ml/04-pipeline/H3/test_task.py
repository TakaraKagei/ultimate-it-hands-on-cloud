"""CA01-ML-004-H3 のチェック内容（見張りと学び直しの結果）。"""

from helpers import load_yaml


def r():
    return load_yaml("results.yml")


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_見張りの結果():
    m = r().get("monitor") or {}
    assert m.get("baseline_rule_fired") == 0, "01の条件は、1月に何回満たされた？（monitor.py の結果）"
    alerts = m.get("bias_alerts") or []
    assert [a.get("store") for a in alerts] == ["S03"], "偏りで知らせた店"


def test_2_パイプラインの両方の流れ():
    pl = r().get("pipeline") or {}
    assert (pl.get("passed") or {}).get("status") == "Succeeded", "合格の流れ"
    assert (pl.get("failed") or {}).get("status") == "Failed", "合格の線を上げて、失敗の流れも確かめよう"
    assert num(pl["passed"].get("seconds")), "かかった秒数"


def test_3_学び直しの効き目():
    e = r().get("retrain_effect") or {}
    assert num(e.get("before")) and num(e.get("after")), "S03 の偏り（before・after）"
    assert abs(e["after"]) < abs(e["before"]), "学び直して、偏りは小さくなった？"
    assert str(e.get("trained_until")) == "2026-01-14", "S03 を知らせた日までのデータで学び直そう"


def test_4_これからの見張りと承認():
    x = r()
    rules = " ".join(map(str, x.get("new_rule") or []))
    assert len(x.get("new_rule") or []) >= 2 and "偏り" in rules, "店ごとの偏りを、見張りの条件に足そう"
    assert len(x.get("approval") or []) >= 1, "承認する前に、人が確かめること"
