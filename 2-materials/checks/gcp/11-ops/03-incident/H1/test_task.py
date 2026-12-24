"""CG01-OPS-003-H1 のチェック内容（Cloud Logging のログから、原因と影響を絞り込む）。"""

from helpers import load, read


def entry(release, coupon, error):
    return {"jsonPayload": {"release": release, "coupon": coupon, "error": error}}


def req(ts, status):
    return {"timestamp": ts, "httpRequest": {"status": status}}


def test_1_内訳():
    i = load("investigate")
    es = [entry("2027.07.2", "SUMMER", "KeyError")] * 3 + [entry("2027.07.2", "WELCOME", "KeyError")] + [entry("2027.07.1", "-", "PaymentError")]
    rows = i.causes(es)
    assert rows[0] == {"release": "2027.07.2", "coupon": "SUMMER", "error": "KeyError", "n": 3}, "版・クーポン・エラーの組ごとに数え、多い順に"
    assert i.top_cause(rows) == ("2027.07.2", "SUMMER", "KeyError", 3)
    assert i.top_cause([]) is None, "失敗がないときは None"
    assert abs(i.share(rows, "release", "2027.07.2") - 4 / 5) < 1e-9, "失敗のうち、新しい版の割合"


def test_2_1分ごと():
    i = load("investigate")
    es = [req("2027-07-01T01:02:10.5Z", 200), req("2027-07-01T01:02:50Z", 500), req("2027-07-01T01:03:01Z", 200)]
    tl = i.timeline(es)
    assert tl == [{"minute": "2027-07-01T01:02", "total": 2, "bad": 1}, {"minute": "2027-07-01T01:03", "total": 1, "bad": 0}], \
        "リクエストのログを、1分ごとの件数と失敗（5xx）にまとめる"


def test_3_影響の範囲():
    i = load("investigate")
    tl = [{"minute": f"2027-07-01T01:0{m}", "total": 90, "bad": b} for m, b in enumerate([0, 1, 30, 35, 2, 0])]
    w = i.incident_window(tl)
    assert (w["first"], w["last"], w["minutes"], w["total"], w["bad"]) == ("2027-07-01T01:02", "2027-07-01T01:03", 2, 180, 65), \
        "失敗の割合が5%を超えた最初と最後の分、その間の件数と失敗の数"
    assert i.incident_window(tl[:2]) is None


def test_4_絞り込み():
    s = read("investigate.py")
    assert "run.googleapis.com%2Frequests" in s, "影響は、入口のリクエストのログで数える"
    assert "jsonPayload" in s and "severity>=ERROR" in s, "原因は、アプリのログ（jsonPayload）で探す"
