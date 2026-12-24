"""CA01-K8S-002-H2 のチェック内容（分かれているかを確かめ、結果をまとめる）。"""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from helpers import load, load_yaml


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_バケットを読めるか():
    m = load("isolation")

    class ClientError(Exception):   # boto3 の失敗と同じく、response に状態コードを持つ
        def __init__(self, code):
            self.response = {"ResponseMetadata": {"HTTPStatusCode": code}}

    def read(bucket, name):
        if bucket != "mine":
            raise ClientError(403)
        return b"{}"

    assert m.bucket(read, "mine") == 200, "読めたら 200"
    assert m.bucket(read, "other") == 403, "読めなければ、その状態コード（403）"


def test_2_届くか():
    m = load("isolation")

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.handle_request, daemon=True).start()
    code, ms = m.reach(f"http://127.0.0.1:{srv.server_port}/healthz")
    assert code == 200 and num(ms), "届いたら、状態コードとミリ秒"
    code, ms = m.reach("http://127.0.0.1:9/healthz", timeout=1)
    assert code == 0, "届かなければ 0"


def test_3_分かれていた():
    i = load_yaml("results.yml").get("isolation") or {}
    assert i.get("own_bucket") == 200 and i.get("other_bucket") == 403, "自分のバケットは読め、ほかのテナントのは読めない"
    assert i.get("other_api") == 0, "ほかのテナントの API には届かない"


def test_4_入口と時間():
    r = load_yaml("results.yml")
    g = (r.get("alb") or {}).get("host_routing") or {}
    assert 404 in g.values() and list(g.values()).count(200) >= 2, "知らないホスト名は 404、テナントのホスト名は 200"
    w = (r.get("alb") or {}).get("without_lb_rule") or {}
    assert w, "ロードバランサの送信元を許さないと、どうなったか"
    t = r.get("timings_seconds") or {}
    assert all(num(t.get(k)) for k in ("cluster_create", "first_pod_ready", "alb_first_200")), "かかった時間"
