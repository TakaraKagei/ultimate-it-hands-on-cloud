"""CA01-OPS-001-H2 のチェック内容（エラーバジェットと燃え方の計算）。"""

import math

from helpers import load


def test_1_予算():
    b = load("budget")
    assert b.budget_minutes(0.995) == 201.6, "99.5% で 28日なら、201.6分"
    assert b.budget_minutes(0.999, days=30) == 43.2, "99.9% で 30日なら、43.2分"
    assert b.allowed_bad(120000, 0.995) == 600, "12万件のうち、失敗してよいのは？"


def test_2_燃え方():
    b = load("budget")
    assert math.isclose(b.burn_rate(900, 120000, 0.995), 1.5), "失敗の割合 0.75% は、許す割合 0.5% の何倍？"
    assert b.burn_rate(0, 0, 0.995) == 0, "件数が0なら、燃え方は0"
    assert math.isclose(b.days_to_exhaust(14.4), 28 / 14.4), "燃え方 14.4 倍なら、何日で使い切る？"
    assert math.isclose(b.budget_used(300, 120000, 0.995), 0.5), "予算の何割を使ったか"


def test_3_起こすかどうか():
    b = load("budget")
    assert b.decide({"5m": 20, "1h": 15}) == "page", "長い窓と短い窓の両方が 14.4 倍を超えたら、起こす"
    assert b.decide({"5m": 2, "1h": 15}) == "none", "短い窓が戻っていたら（もう直っている）、起こさない"
    assert b.decide({"5m": 30, "1h": 3}) == "none", "短い窓だけが高い（すぐ戻る小さな失敗）なら、起こさない"
    assert b.decide({"30m": 7, "6h": 6.5}) == "page", "ゆっくりでも、6時間 6倍なら起こす"
    assert b.decide({"6h": 1.2, "3d": 1.1}) == "ticket", "3日で 1倍を超えたら、あとで見る"
