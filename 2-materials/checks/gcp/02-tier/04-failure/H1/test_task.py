"""CG01-TIER-004-H1 のチェック内容（障害試験のあいだ、止まった時間を数える）。"""

import tempfile
from pathlib import Path

from helpers import load


def probe():
    return load("probe")


def test_1_成功と失敗の見分け():
    p = probe()
    assert p.is_ok(200) and p.is_ok(301), "2xx と 3xx は成功にしよう"
    assert not p.is_ok(502) and not p.is_ok(503), "5xx は失敗"
    assert not p.is_ok(0), "つながらなかった（0）も失敗"


def test_2_止まった区間を見つける():
    s = [(0, 200), (0.5, 200), (1, 502), (1.5, 0), (2, 502), (2.5, 200), (3, 503), (3.5, 200)]
    got = probe().outages(s)
    assert [tuple(x) for x in got] == [(1, 2.5, 3), (3, 3.5, 1)], \
        "outages は (失敗の始まり, 次に成功した時刻, 失敗の回数) の並びを返そう"


def test_3_最後まで失敗のまま():
    got = probe().outages([(0, 200), (1, 503), (2, 0)])
    assert [tuple(x) for x in got] == [(1, 2, 2)], "最後まで失敗のときは、最後の失敗の時刻を終わりにしよう"
    assert probe().outages([(0, 200), (1, 200)]) == [], "失敗がなければ空のリスト"


def test_4_まとめの数字():
    s = [(0, 200), (0.5, 200), (1, 502), (1.5, 0), (2, 502), (2.5, 200), (3, 503), (3.5, 200)]
    got = probe().summarize(s)
    assert got["total"] == 8 and got["failed"] == 4, "total（呼んだ回数）と failed（失敗の回数）"
    assert got["success_rate"] == 50.0, "success_rate は成功の割合（%）"
    assert got["outages"] == 2 and got["longest_outage_sec"] == 1.5, "outages（区間の数）と longest_outage_sec（いちばん長い区間の秒数）"


def test_5_記録を読み直せる():
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "probe.csv"
        f.write_text("t,status,latency_ms\n10.0,200,12\n10.5,503,30\n11.0,200,15\n", encoding="utf-8")
        got = probe().load(str(f))
    assert [tuple(x) for x in got] == [(10.0, 200), (10.5, 503), (11.0, 200)], \
        "load は CSV（t,status,latency_ms）を (時刻の小数, 状態コードの整数) の並びにしよう"
