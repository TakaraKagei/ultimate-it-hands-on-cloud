"""CA01-OPS-001-H1 のチェック内容（こだまEC の SLO の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("slo.yml")


def test_1_お客さまから見たSLI():
    j = d().get("user_journeys") or []
    assert j and j[0] == "checkout", "いちばん大事なのは、お客さまのどの行動？（ヒアリングの木霊さんの言葉）"
    s = d().get("slis") or {}
    assert {"checkout_availability", "products_latency"} <= set(s), "注文の可用性と、商品の一覧の待ち時間"
    a = s["checkout_availability"]
    assert "5xx" in str(a.get("good")) and a.get("total"), "よい件数（5xx でないもの）と、全部の件数"


def test_2_SLOとエラーバジェット():
    s = d().get("slos") or {}
    c = s.get("checkout_availability") or {}
    assert c.get("target") == 0.995 and c.get("window_days") == 28, "注文の可用性は 99.5%、28日で"
    b = d().get("error_budget") or {}
    assert abs(float(b.get("checkout_full_outage_minutes", 0)) - 201.6) < 0.5, "28日で、全部止まってよいのは何分？"


def test_3_燃え方のアラート():
    al = {a.get("name"): a for a in d().get("alerts") or []}
    f = al.get("checkout_fast_burn") or {}
    assert f.get("burn_rate") == 14.4 and f.get("long_window") == "1h" and f.get("short_window") == "5m", \
        "速く燃えたら起こす：燃え方 14.4 倍、窓は 1時間と 5分"
    assert f.get("action") == "page", "速く燃えたら、すぐに人を起こす"
    assert any(a.get("action") == "ticket" for a in al.values()), "起こさずに、あとで見るもの（ticket）も分けよう"


def test_4_起こさないもの():
    n = [x.get("metric") for x in d().get("not_alerting") or []]
    assert "cpu_utilization" in n, "CPU の使い方で起こすのをやめよう（ヒアリングの困りごと）"
    assert d().get("budget_policy"), "予算を使ったときに、どうするかの約束"
