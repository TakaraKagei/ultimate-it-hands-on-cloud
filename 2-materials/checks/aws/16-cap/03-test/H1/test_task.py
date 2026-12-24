"""CA01-CAP-003-H1 のチェック内容（負荷試験のプログラム）。手元に小さな偽物の API を立てて確かめる。"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from helpers import load


def mod():
    return load("loadtest")


class Fake(BaseHTTPRequestHandler):
    """枠が3つの偽物の API。わざと「1回目の空きの確認」だけ 500 を返すこともできる。"""
    lock = threading.Lock()
    left = 3
    fail_first_view = False

    def log_message(self, *a):
        pass

    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length", 0)))
        with Fake.lock:
            ok = Fake.left > 0
            Fake.left -= 1 if ok else 0
        self._send(201 if ok else 409, {})

    def do_GET(self):
        with Fake.lock:
            fail, Fake.fail_first_view = Fake.fail_first_view, False
        self._send(500 if fail else 200, {"slots": []})


def serve():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def test_1_百分位():
    m = mod()
    assert m.percentile([5, 1, 3, 2, 4], 50) == 3
    assert m.percentile(list(range(1, 101)), 95) == 95, "近い順位の方法（100件なら95番目）"
    assert m.percentile([], 95) == 0


def test_2_まとめる():
    s = mod().summarize([(201, 10.0), (409, 20.0), (503, 30.0), (0, 40.0)])
    assert s["count"] == 4 and s["by_status"] == {"0": 1, "201": 1, "409": 1, "503": 1}
    assert s["error_rate"] == 0.5, "5xx とつながらなかったもの（0）を誤りに数える。409 は誤りではない"


def test_3_問題を見つける():
    m = mod()
    ok = {"count": 10, "by_status": {"201": 3, "409": 7}, "p95_ms": 100, "error_rate": 0}
    peak = {"count": 10, "by_status": {"200": 10}, "p95_ms": 100, "error_rate": 0}
    assert m.check(ok, peak, 3, 1000) == []
    over = dict(ok, by_status={"201": 4, "409": 6})
    assert any("OVERSOLD" in p for p in m.check(over, peak, 3, 1000)), "枠を超えたら OVERSOLD"
    slow = dict(peak, p95_ms=1500)
    assert any("SLOW" in p for p in m.check(ok, slow, 3, 1000)), "peak の p95 が SLO を超えたら SLOW"
    thr = dict(peak, by_status={"200": 9, "429": 1})
    assert any("THROTTLED" in p for p in m.check(ok, thr, 3, 1000)), "429 も問題として出す"


def test_4_偽物のAPIで試す():
    m = mod()
    Fake.left, Fake.fail_first_view = 3, True
    srv, url = serve()
    try:
        rush = m.summarize(m.rush_test(url, "2028-04-03", "north", 10, 4))
        assert rush["by_status"] == {"201": 3, "409": 7}, f"同時に送っても、枠の3件だけ通る（{rush['by_status']}）"
        peak = m.summarize(m.peak_test(url, "2028-04-03", 10, 1))
        assert peak["count"] == 10 and peak["by_status"].get("500") == 1, "毎秒10件を1秒で10件。500 も数える"
    finally:
        srv.shutdown()
