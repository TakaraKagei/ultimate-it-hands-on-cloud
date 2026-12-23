"""CA01-ML-001-H1 のチェック内容（需要予測の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_何をいつ予測するか():
    p = d().get("problem", {})
    assert p.get("target") == "qty", "problem.target は、売れた数（qty）"
    assert set(p.get("unit") or []) == {"date", "store_id", "item"}, "problem.unit は、日・店・商品の3つ"
    assert p.get("horizon_days") == 7, "problem.horizon_days：豆の発注は1週間先まで使う"


def test_2_ベースラインと評価の指標():
    x = d()
    b = x.get("baseline", {})
    assert b.get("method") == "same_weekday_last_week", "baseline.method は、いまの店長のやり方（先週の同じ曜日）"
    assert isinstance(b.get("wape_pct"), (int, float)) and 15 <= b["wape_pct"] <= 25, \
        "baseline.wape_pct には、baseline.py で測った値を入れよう"
    m = x.get("metric", {})
    assert m.get("primary") == "WAPE", "metric.primary は WAPE"
    assert m.get("why_not_mape"), "metric.why_not_mape：MAPE を使わない理由を書こう（数の小さい日に何が起きる？）"
    assert "item" in (m.get("report_by") or []), "metric.report_by：商品ごとにも見よう"


def test_3_時間で分けて漏れを防ぐ():
    x = d()
    s = x.get("split", {})
    assert s.get("method") == "time", "split.method：日付をばらばらに分けない。時間で分ける"
    assert s.get("why_not_random"), "split.why_not_random：ばらばらに分けると何が起きるかを書こう"
    f = x.get("features", {})
    use = f.get("use") or []
    assert "lag_1" not in use, "7日先を予測するとき、前の日の数（lag_1）はまだ分からない"
    leak = f.get("leakage") or {}
    assert "temp_max" in leak, "features.leakage.temp_max：学習の気温は実際の値、予測のときは？"


def test_4_データの問題と合格の線():
    x = d()
    di = x.get("data_issues", {})
    for k in ("closed_days", "new_store", "drift"):
        assert di.get(k), f"data_issues.{k} を書こう（ヒアリングのメモの「気になること」）"
    a = x.get("acceptance", {})
    base = x.get("baseline", {}).get("wape_pct", 0)
    t = a.get("wape_target_pct")
    assert isinstance(t, (int, float)) and t < base, "acceptance.wape_target_pct は、ベースラインより小さく"


def test_5_動かし方と学び直し():
    x = d()
    sv = x.get("serving", {})
    assert sv.get("daily") and sv.get("on_demand"), "serving.daily（毎朝）と serving.on_demand（店長が押したとき）を書こう"
    r = x.get("retrain", {})
    assert r.get("schedule") and r.get("trigger"), "retrain.schedule と retrain.trigger（何が起きたら学び直すか）を書こう"
    c = x.get("cost", {})
    assert isinstance(c.get("month_usd"), (int, float)) and c.get("within_budget") is True, \
        "cost.month_usd と、月5,000円に収まるか（within_budget）"
