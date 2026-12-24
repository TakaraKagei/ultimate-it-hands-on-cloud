"""CA01-K8S-003-H1 のチェック内容（負荷をかけて、10秒ごとにまとめる）。"""

from helpers import load


def test_1_時間で分ける():
    m = load("load")
    out = [(100.0, 200, 50), (101.0, 200, 70), (105.0, 503, 10), (112.0, 200, 30)]
    rows = m.summarize(out, 100.0, 20)
    assert [r["t"] for r in rows] == [0, 10], "10秒ごとに1行"
    assert rows[0]["n"] == 3 and rows[0]["errors"] == 1, "件数と、200 以外の数"
    assert rows[1]["n"] == 1 and rows[1]["errors"] == 0


def test_2_待ち時間は成功だけで():
    m = load("load")
    out = [(100.0, 200, 50), (101.0, 200, 70), (105.0, 0, 10000)]
    r = m.summarize(out, 100.0, 10)[0]
    assert r["p50"] == 60, "p50 は成功した分の中央値（失敗の時間は混ぜない）"
    assert r["p95"] is None, "20件より少なければ p95 は出さない"


def test_3_p95():
    m = load("load")
    out = [(100.0 + i * 0.1, 200, i + 1) for i in range(40)]
    r = m.summarize(out, 100.0, 10)[0]
    assert r["p50"] == 20 and r["p95"] in (38, 39), "p95：遅いほうから5%のところ"


def test_4_状態コードの数():
    m = load("load")
    assert m.codes([(0, 200, 1), (0, 200, 1), (0, 0, 1)]) == {200: 2, 0: 1}, "状態コードごとの件数（届かないは 0）"
