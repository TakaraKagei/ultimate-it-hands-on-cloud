"""相手のクラウドのサーバーを試し続ける（13-net の 03 で使う。最初からあるファイル）。

- 8080 番で、自分のクラウドの名前を返す
- 10秒ごとに、相手の 8080 番を呼び、結果を「PEER {JSON}」の1行でコンソールに書く
  （外に出られないサーバーでも、コンソールの出力は外から読める）
"""

import argparse
import json
import socket
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 8080


def make_handler(cloud):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps({"cloud": cloud, "host": socket.gethostname()}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # 呼ばれるたびの記録は出さない
            pass
    return Handler


def check(target, timeout=3):
    """相手を呼び、{"result": 相手のクラウドの名前 / "TIMEOUT", "ms": かかった時間} を返す。"""
    start = time.time()
    try:
        with urllib.request.urlopen(f"http://{target}:{PORT}/", timeout=timeout) as r:
            result = json.loads(r.read()).get("cloud", "?")
    except OSError:
        result = "TIMEOUT"
    return {"result": result, "ms": round((time.time() - start) * 1000)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cloud", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--console", default="/dev/console")
    args = ap.parse_args()
    server = HTTPServer(("0.0.0.0", PORT), make_handler(args.cloud))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    while True:
        line = "PEER " + json.dumps({"from": args.cloud, "t": time.strftime("%H:%M:%S", time.gmtime()), **check(args.target)})
        print(line, flush=True)
        try:
            with open(args.console, "w") as c:
                c.write(line + "\n")
        except OSError:
            pass
        time.sleep(10)


if __name__ == "__main__":
    main()
