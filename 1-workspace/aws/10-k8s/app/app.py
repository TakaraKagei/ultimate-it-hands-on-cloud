"""シフトくん API（テナントごとに1つ動かす）。

環境変数：TENANT（テナントの id）・BUCKET（そのテナントのシフトを置くバケット）・PORT（既定 8080）
GET /healthz：生きているか　GET /readyz：バケットを読めるか　GET /shifts：今週のシフト
S3 は boto3 で読む。EKS Pod Identity では、boto3 がコンテナの環境変数（AWS_CONTAINER_CREDENTIALS_FULL_URI）から
自動で一時的な認証情報をもらう（キーを置かない）。
"""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import boto3
from botocore.exceptions import BotoCoreError, ClientError

TENANT = os.environ["TENANT"]
BUCKET = os.environ["BUCKET"]
s3 = boto3.client("s3", region_name=os.environ.get("AWS_REGION", "ap-northeast-1"))


def read_object(bucket, name):
    return s3.get_object(Bucket=bucket, Key=name)["Body"].read()


def burn(ms):
    """負荷試験のために、CPU を ms ミリ秒使う。"""
    end = time.time() + ms / 1000
    x = 0
    while time.time() < end:
        x += 1
    return x


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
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
            except (BotoCoreError, ClientError) as e:
                return self.send(503, {"error": str(e)[:200]})
            if path == "/readyz":
                return self.send(200, {"ok": True})
            if "work=" in self.path:
                burn(min(int(self.path.split("work=")[1].split("&")[0]), 500))
            return self.send(200, body)
        return self.send(404, {"error": "not found"})

    def log_message(self, fmt, *args):  # 1行の JSON で標準出力に出す（CloudWatch Logs で読みやすく）
        print(json.dumps({"tenant": TENANT, "msg": fmt % args}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    ThreadingHTTPServer(("", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()
