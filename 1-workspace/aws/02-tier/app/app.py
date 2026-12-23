"""まるやまスーパー ネットスーパーの注文API（練習用）。

標準ライブラリと psycopg2 だけで動く。設定は環境変数で受け取る。
  DB_HOST・DB_PORT・DB_NAME・DB_USER・DB_PASSWORD … データベースの接続先
  DB_SSLMODE・DB_SSLROOTCERT … TLS の確かめ方と、信頼する認証局の証明書のファイル
  INSTANCE_NAME・ZONE … どのサーバー・どのゾーンが返事をしたかを見せるため
  PORT … 待ち受けるポート（既定 8080）

エンドポイント
  GET  /health       データベースに SELECT 1 ができれば 200、できなければ 503
  GET  /api/orders   最新の注文 10 件
  POST /api/orders   {"item": "牛乳", "qty": 2} を受け取って保存する
"""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg2

INSTANCE = os.environ.get("INSTANCE_NAME", "local")
ZONE = os.environ.get("ZONE", "local")


def connect():
    # リクエストごとに接続する（フェイルオーバーのあと、古い接続を使い続けないため）
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ.get("DB_NAME", "shop"),
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=3,
        # verify-full：証明書が正しいか、接続先の名前と合っているかまで確かめる
        sslmode=os.environ.get("DB_SSLMODE", "verify-full"),
        sslrootcert=os.environ.get("DB_SSLROOTCERT"),
    )


def init_db():
    for attempt in range(30):
        try:
            with connect() as conn, conn.cursor() as cur:
                cur.execute(
                    """CREATE TABLE IF NOT EXISTS orders (
                         id SERIAL PRIMARY KEY,
                         item TEXT NOT NULL,
                         qty INTEGER NOT NULL CHECK (qty BETWEEN 1 AND 99),
                         served_by TEXT NOT NULL,
                         created_at TIMESTAMPTZ NOT NULL DEFAULT now())"""
                )
            return
        except psycopg2.OperationalError as e:
            print(f"DB not ready ({attempt + 1}/30): {e}", flush=True)
            time.sleep(5)
    raise SystemExit("could not connect to the database")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            try:
                with connect() as conn, conn.cursor() as cur:
                    cur.execute("SELECT 1")
                self.send_json(200, {"status": "ok", "instance": INSTANCE, "zone": ZONE})
            except psycopg2.Error as e:
                self.send_json(503, {"status": "db-error", "instance": INSTANCE, "error": type(e).__name__})
        elif self.path == "/api/orders":
            with connect() as conn, conn.cursor() as cur:
                cur.execute("SELECT id, item, qty, served_by, created_at FROM orders ORDER BY id DESC LIMIT 10")
                rows = [
                    {"id": r[0], "item": r[1], "qty": r[2], "served_by": r[3], "created_at": r[4].isoformat()}
                    for r in cur.fetchall()
                ]
            self.send_json(200, {"orders": rows, "instance": INSTANCE, "zone": ZONE})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/orders":
            self.send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(min(length, 10_000)) or b"{}")
            item, qty = str(body["item"])[:100], int(body["qty"])
        except (ValueError, KeyError, TypeError):
            self.send_json(400, {"error": "item と qty（1〜99）を JSON で送ってください"})
            return
        try:
            with connect() as conn, conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO orders (item, qty, served_by) VALUES (%s, %s, %s) RETURNING id",
                    (item, qty, INSTANCE),
                )
                order_id = cur.fetchone()[0]
        except psycopg2.errors.CheckViolation:
            self.send_json(400, {"error": "qty は 1〜99 にしてください"})
            return
        self.send_json(201, {"id": order_id, "instance": INSTANCE, "zone": ZONE})

    def log_message(self, fmt, *args):
        print(f"{self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "8080"))
    print(f"listening on :{port} as {INSTANCE} ({ZONE})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
