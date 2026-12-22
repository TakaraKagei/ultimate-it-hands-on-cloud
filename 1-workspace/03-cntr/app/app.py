"""ゆるりフィット 会員チェックインAPI（架空）。

- POST /checkins                       {"member_id": "M0001", "gym": "shibuya", "token": "..."}
- GET  /members/<member_id>/checkins   ?month=2026-12
- GET  /health（/healthz は Cloud Run が予約しているので使わない）

token は、入口の QR コードに入っている値。HMAC-SHA256(QR_SECRET, "member_id:日付") の16進数。
データの置き場所は、環境変数 STORE で選ぶ（memory・dynamodb・firestore）。
"""

import hashlib
import hmac
import json
import logging
import os
import re
import signal
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

JST = timezone(timedelta(hours=9))
MEMBER_RE = re.compile(r"^M\d{4}$")
GYMS = {"shibuya", "nakano", "kichijoji"}
VERSION = os.environ.get("APP_VERSION", "dev")

logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")
log = logging.getLogger("checkin")


def log_json(**fields):
    """1行に1つの JSON を書く。CloudWatch Logs と Cloud Logging が項目として読める。"""
    fields.setdefault("severity", "INFO")
    log.info(json.dumps(fields, ensure_ascii=False))


def qr_secret():
    secret = os.environ.get("QR_SECRET", "")
    if len(secret) < 32:
        raise SystemExit("QR_SECRET（32文字以上）が設定されていません")
    return secret.encode()


def expected_token(secret, member_id, day):
    return hmac.new(secret, f"{member_id}:{day}".encode(), hashlib.sha256).hexdigest()


# ---- データの置き場所 -------------------------------------------------------

class MemoryStore:
    def __init__(self):
        self.items = {}
        self.lock = threading.Lock()

    def put(self, member_id, checked_at, gym):
        with self.lock:
            self.items.setdefault(member_id, []).append({"checked_at": checked_at, "gym": gym})

    def month(self, member_id, month):
        with self.lock:
            return sorted((x for x in self.items.get(member_id, []) if x["checked_at"].startswith(month)),
                          key=lambda x: x["checked_at"])

    def ping(self):
        return True


class DynamoStore:
    """パーティションキー member_id、ソートキー checked_at（文字列）。"""

    def __init__(self, table):
        import boto3
        self.table = boto3.resource("dynamodb").Table(table)

    def put(self, member_id, checked_at, gym):
        self.table.put_item(Item={"member_id": member_id, "checked_at": checked_at, "gym": gym})

    def month(self, member_id, month):
        from boto3.dynamodb.conditions import Key
        res = self.table.query(KeyConditionExpression=Key("member_id").eq(member_id) & Key("checked_at").begins_with(month))
        return [{"checked_at": i["checked_at"], "gym": i["gym"]} for i in res["Items"]]

    def ping(self):
        self.table.load()
        return True


class FirestoreStore:
    """members/<member_id>/checkins/<checked_at> に置く。"""

    def __init__(self, collection):
        from google.cloud import firestore
        self.db = firestore.Client()
        self.collection = collection

    def _checkins(self, member_id):
        return self.db.collection(self.collection).document(member_id).collection("checkins")

    def put(self, member_id, checked_at, gym):
        self._checkins(member_id).document(checked_at).set({"checked_at": checked_at, "gym": gym})

    def month(self, member_id, month):
        q = (self._checkins(member_id)
             .where("checked_at", ">=", month)
             .where("checked_at", "<", month + "\uffff")
             .order_by("checked_at"))
        return [d.to_dict() for d in q.stream()]

    def ping(self):
        list(self.db.collection(self.collection).limit(1).stream())
        return True


def make_store():
    kind = os.environ.get("STORE", "memory")
    if kind == "dynamodb":
        return DynamoStore(os.environ["TABLE"])
    if kind == "firestore":
        return FirestoreStore(os.environ.get("COLLECTION", "members"))
    return MemoryStore()


# ---- HTTP -----------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "checkin"
    sys_version = ""

    def log_message(self, fmt, *args):  # 標準の1行ログは使わない
        pass

    def send_json(self, status, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        self.status = status

    def handle_one_request(self):
        self.start, self.status = time.monotonic(), 0
        super().handle_one_request()
        if getattr(self, "command", None):
            log_json(method=self.command, path=self.path.split("?")[0], status=self.status,
                     latency_ms=round((time.monotonic() - self.start) * 1000), version=VERSION,
                     severity="ERROR" if self.status >= 500 else "INFO")

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path == "/health":
            return self.send_json(200, {"status": "ok", "version": VERSION})
        m = re.fullmatch(r"/members/(M\d{4})/checkins", path)
        if m:
            params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            month = params.get("month", datetime.now(JST).strftime("%Y-%m"))
            if not re.fullmatch(r"\d{4}-\d{2}", month):
                return self.send_json(400, {"error": "month は YYYY-MM で指定してください"})
            try:
                items = self.server.store.month(m.group(1), month)
            except Exception as e:  # 置き場所のエラーは 503 にして、ログに残す
                log_json(severity="ERROR", event="store_error", error=type(e).__name__, detail=str(e)[:200])
                return self.send_json(503, {"error": "一時的に使えません"})
            return self.send_json(200, {"member_id": m.group(1), "month": month, "checkins": items})
        self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/checkins":
            return self.send_json(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(min(length, 4096)) or b"{}")
            member_id, gym, token = str(body["member_id"]), str(body["gym"]), str(body["token"])
        except (ValueError, KeyError, TypeError):
            return self.send_json(400, {"error": "member_id・gym・token を JSON で送ってください"})
        if not MEMBER_RE.match(member_id) or gym not in GYMS:
            return self.send_json(400, {"error": "member_id か gym が正しくありません"})
        now = datetime.now(JST)
        if not hmac.compare_digest(token, expected_token(self.server.secret, member_id, now.strftime("%Y-%m-%d"))):
            log_json(severity="WARNING", event="invalid_token", member_id=member_id, gym=gym)
            return self.send_json(403, {"error": "QR コードが正しくないか、期限切れです"})
        checked_at = now.isoformat(timespec="seconds")
        try:
            self.server.store.put(member_id, checked_at, gym)
        except Exception as e:
            log_json(severity="ERROR", event="store_error", error=type(e).__name__, detail=str(e)[:200])
            return self.send_json(503, {"error": "一時的に使えません"})
        self.send_json(201, {"member_id": member_id, "gym": gym, "checked_at": checked_at})


def main():
    port = int(os.environ.get("PORT", "8080"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    server.secret = qr_secret()
    server.store = make_store()
    server.daemon_threads = True

    def stop(signum, _frame):
        # ECS も Cloud Run も、止める前に SIGTERM を送る。受付をやめてから終わる
        log_json(event="shutdown", signal=signum)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    log_json(event="start", port=port, store=type(server.store).__name__, version=VERSION)
    server.serve_forever()
    server.server_close()


if __name__ == "__main__":
    main()
