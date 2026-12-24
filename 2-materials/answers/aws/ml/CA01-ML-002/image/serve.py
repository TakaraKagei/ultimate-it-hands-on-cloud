"""推論のサーバー（SageMaker のエンドポイントで動かす）。

SageMaker は「docker run イメージ serve」で起動し、8080番に次を送る。
- GET /ping：準備ができたら 200 を返す
- POST /invocations：{"instances": [[...], ...]} を受け取り、{"predictions": [...]} を返す
モデルは /opt/ml/model/ に展開されている（model.tar.gz の中身）。
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import joblib
import pandas as pd

from features import FEATURES

MODEL = joblib.load(os.path.join(os.environ.get("SM_MODEL_DIR", "/opt/ml/model"), "model.joblib"))
MAX_ROWS = 1000


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/ping":
            self._send(200, {"status": "ok"})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/invocations":
            return self._send(404, {"error": "not found"})
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            rows = body["instances"]
            if not (0 < len(rows) <= MAX_ROWS) or any(len(r) != len(FEATURES) for r in rows):
                raise ValueError(f"instances は1〜{MAX_ROWS}行、各行 {len(FEATURES)} 個の数")
            preds = MODEL.predict(pd.DataFrame(rows, columns=FEATURES, dtype=float))
        except (ValueError, KeyError, TypeError) as e:
            return self._send(400, {"error": str(e)})
        self._send(200, {"predictions": [round(float(p), 2) for p in preds]})

    def log_message(self, fmt, *args):  # 1件ごとのログは出さない（CloudWatch の量を抑える）
        pass


def main():
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()


if __name__ == "__main__":
    main()
