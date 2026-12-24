"""シフトくん API（テナントごとに1つ動かす）。

環境変数：TENANT（テナントの id）・BUCKET（そのテナントのシフトを置くバケット）・PORT（既定 8080）
GET /healthz：生きているか　GET /readyz：バケットを読めるか　GET /shifts：今週のシフト
Cloud Storage は、ライブラリを使わず、メタデータサーバーのトークンと REST で読む
（GKE の Workload Identity Federation では、Kubernetes のサービスアカウントの身分のトークンが返る）。
"""

import json
import os
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TENANT = os.environ["TENANT"]
BUCKET = os.environ["BUCKET"]
TOKEN_URL = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
_token = {"value": None, "exp": 0}


def token():
    if time.time() > _token["exp"] - 60:
        req = urllib.request.Request(TOKEN_URL, headers={"Metadata-Flavor": "Google"})
        with urllib.request.urlopen(req, timeout=5) as r:
            d = json.load(r)
        _token.update(value=d["access_token"], exp=time.time() + d["expires_in"])
    return _token["value"]


def read_object(bucket, name):
    url = f"https://storage.googleapis.com/storage/v1/b/{bucket}/o/{name}?alt=media"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token()}"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return r.read()


def burn(ms):
    """負荷試験のために、CPU を ms ミリ秒使う。"""
    end = time.time() + ms / 1000
    x = 0
    while time.time() < end:
        x += 1
    return x


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/healthz":
            return self.send(200, {"ok": True})
        if path in ("/readyz", "/shifts"):
            try:
                body = read_object(BUCKET, "shifts.json")
            except (urllib.error.URLError, OSError) as e:
                return self.send(503, {"error": str(e)[:200]})
            if path == "/readyz":
                return self.send(200, {"ok": True})
            if "work=" in self.path:
                burn(min(int(self.path.split("work=")[1].split("&")[0]), 500))
            return self.send(200, body)
        return self.send(404, {"error": "not found"})

    def log_message(self, fmt, *args):  # 1行の JSON で標準出力に出す（Cloud Logging が拾う）
        print(json.dumps({"tenant": TENANT, "msg": fmt % args}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
