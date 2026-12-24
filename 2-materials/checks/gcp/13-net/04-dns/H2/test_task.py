"""CG01-NET-004-H2 のチェック内容（名前を引き、期待と比べる）。"""

import socket

from helpers import TARGET, load


def mod():
    return load("dnsprobe", TARGET / "probe")


def fake(table):
    """名前 → アドレスのリスト。なければ gaierror（EAI_NONAME）。"""
    def lookup(name, port, family, kind):
        if name not in table:
            raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")
        return [(family, kind, 6, "", (a, 0)) for a in table[name]]
    return lookup


def test_1_アドレスを並べる():
    d = mod()
    look = fake({"api.factory.yamabiko.internal": ["10.16.0.2", "10.16.0.2"], "a.example": ["203.0.113.9", "203.0.113.1"]})
    assert d.resolve("api.factory.yamabiko.internal", look) == ["10.16.0.2"], "同じアドレスは1つにまとめる"
    assert d.resolve("a.example", look) == ["203.0.113.1", "203.0.113.9"], "アドレスは並べて返す"


def test_2_名前がない():
    d = mod()
    assert d.resolve("nothing.yamabiko.internal", fake({})) == "NXDOMAIN", "名前がなければ NXDOMAIN"

    def broken(*a):
        raise socket.gaierror(socket.EAI_AGAIN, "Temporary failure")
    assert d.resolve("x", broken) == "ERROR", "名前がないのとは別の失敗は ERROR"


def test_3_期待と比べる():
    d = mod()
    results = {"api": ["10.16.0.2"], "www": "NXDOMAIN", "pub": ["203.0.113.5"], "bad": ["10.16.0.9"]}
    expected = {"api": ["10.16.0.2"], "www": "NXDOMAIN", "pub": "PUBLIC", "bad": "PUBLIC"}
    assert d.compare(results, expected) == [("bad", "PUBLIC", ["10.16.0.9"])], "PUBLIC は、10. で始まらないアドレスが1つ以上"


def test_4_ない名前も違いとして出す():
    d = mod()
    assert d.compare({}, {"api": ["10.16.0.2"]}) == [("api", ["10.16.0.2"], None)], "結果にない名前は、None として違いに出す"
