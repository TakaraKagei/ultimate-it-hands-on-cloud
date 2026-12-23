"""CG01-ML-002-H2 のチェック内容（結果のまとめと判断）。"""

from helpers import load_yaml


def r():
    return load_yaml("results.yml")


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_3つのやり方を同じ期間で比べた():
    x = r()
    for k in ("baseline", "arima_plus", "arima_plus_xreg"):
        v = x.get(k) or {}
        assert num(v.get("days_1_7")) and num(v.get("days_8_28")), f"{k} の days_1_7 と days_8_28（WAPE）を書こう"


def test_2_どこで勝ってどこで負けたか():
    x = r()
    f = " ".join(map(str, x.get("findings") or []))
    assert len(x.get("findings") or []) >= 2, "findings を2つ以上書こう"
    assert "8" in f and ("28" in f or "先" in f), "8〜28日先で何が起きたかを書こう"


def test_3_判断():
    x = r()
    d = x.get("decision") or {}
    best = min(("arima_plus", "arima_plus_xreg"), key=lambda k: x[k]["days_1_7"])
    assert d.get("use_model") == best, "1〜7日先の WAPE がいちばん小さいモデルを選ぼう"
    assert d.get("horizon_days") == 7, "ベースラインに負ける先の日は、出さない"
    assert x[best]["days_1_7"] < x["baseline"]["days_1_7"], "選んだモデルは、同じ期間のベースラインに勝っていること"
    assert d.get("production_weather") == "forecast", "本番で渡す天気は？（漏れ）"
    assert d.get("retrain"), "どれくらいの頻度で学び直すか"
