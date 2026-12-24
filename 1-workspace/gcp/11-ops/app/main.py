"""こだまEC の API（Cloud Run の入口）。

ログは1行の JSON で標準出力に出す。severity を付けると、Cloud Logging がログの重大度として読む。
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import shop


class Handler(BaseHTTPRequestHandler):
    def respond(self, method):
        body = None
        if method == "POST":
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            try:
                body = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                body = None
        code, res, log = shop.handle(method, self.path.split("?")[0], body)
        log["severity"] = log.pop("level")
        trace = self.headers.get("X-Cloud-Trace-Context", "").split("/")[0]
        if trace:
            log["logging.googleapis.com/trace"] = f"projects/{os.environ.get('GOOGLE_CLOUD_PROJECT', '-')}/traces/{trace}"
        print(json.dumps(log, ensure_ascii=False), flush=True)
        data = json.dumps(res, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.respond("GET")

    def do_POST(self):
        self.respond("POST")

    def log_message(self, *args):  # 標準のアクセスログは出さない（Cloud Run がリクエストのログを残す）
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
