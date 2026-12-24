"""CA01-OPS-003-H1 のチェック内容（Logs Insights の結果から、原因と影響を絞り込む）。"""

from helpers import load, read

ROWS = [
    {"release": "2027.07.2", "coupon": "SUMMER", "error": "KeyError: 'min_amount'", "n": "120"},
    {"release": "2027.07.2", "coupon": "WELCOME", "error": "KeyError: 'min_amount'", "n": "40"},
    {"release": "2027.07.1", "coupon": "-", "error": "PaymentError: payment provider timeout", "n": "2"},
]


def test_1_結果の形():
    i = load("investigate")
    raw = [[{"field": "release", "value": "2027.07.2"}, {"field": "n", "value": "3"}, {"field": "@ptr", "value": "x"}]]
    assert i.parse(raw) == [{"release": "2027.07.2", "n": "3"}], "get_query_results の行を辞書にし、@ptr は捨てよう"


def test_2_いちばん多い組():
    i = load("investigate")
    assert i.top_cause(ROWS) == ("2027.07.2", "SUMMER", "KeyError: 'min_amount'", 120), "件数（文字列で返る）を数として比べよう"
    assert i.top_cause([]) is None, "失敗がないときは None"
    assert abs(i.share(ROWS, "release", "2027.07.2") - 160 / 162) < 1e-9, "失敗のうち、新しい版の割合"


def test_3_影響の範囲():
    i = load("investigate")
    tl = [{"minute": f"2027-07-01 01:0{m}:00.000", "total": "90", "bad": b} for m, b in enumerate(["0", "1", "30", "35", "2", "0"])]
    w = i.incident_window(tl)
    assert w["first"].endswith("01:02:00.000") and w["last"].endswith("01:03:00.000"), "失敗の割合が5%を超えた最初と最後の分"
    assert w["minutes"] == 2 and w["total"] == 180 and w["bad"] == 65, "その間の件数と失敗の数"
    assert i.incident_window(tl[:2]) is None, "超えた分がなければ None"


def test_4_クエリ():
    s = read("investigate.py")
    assert "by release, coupon, error" in s, "版・クーポン・エラーの種類ごとに数える"
    assert "bin(1m)" in s, "1分ごとに数えて、影響の範囲を出す"
