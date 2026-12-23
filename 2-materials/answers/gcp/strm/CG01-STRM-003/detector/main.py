"""Pub/Sub の push → Cloud Run。暑すぎる値を、構造化ログに書く（ログベースの指標で数える）"""
import base64
import datetime as dt
import hashlib
import json
import os

from flask import Flask, request
from google.api_core.exceptions import AlreadyExists
from google.cloud import firestore

from rules import BadReading, judge, parse

app = Flask(__name__)
db = firestore.Client()
SEEN = os.environ.get("SEEN_COLLECTION", "uitho-hinata-seen")


def log(severity, **fields):
    print(json.dumps({"severity": severity, **fields}, ensure_ascii=False), flush=True)


def first_time(key: str) -> bool:
    """create は、同じ名前の文書があると失敗する。2回目の配達を数えない"""
    try:
        doc_id = hashlib.sha256(key.encode()).hexdigest()  # 文書の名前に使えない文字（/ など）を避ける
        db.collection(SEEN).document(doc_id).create(
            {"at": firestore.SERVER_TIMESTAMP,
             "expires": dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)})
        return True
    except AlreadyExists:
        return False


@app.post("/")
def push():
    env = request.get_json(silent=True) or {}
    msg = env.get("message", {})
    try:
        r = parse(base64.b64decode(msg.get("data", "")))
    except BadReading as e:
        log("WARNING", msg="bad_reading", reason=str(e), message_id=msg.get("messageId"))
        return ("", 204)  # 直らない値は受け取ったことにする（送り直させない）
    j = judge(r, dt.datetime.now(dt.timezone.utc))
    if j["late"]:
        log("INFO", msg="late", key=j["key"], delay_s=j["delay_s"])
    elif j["hot"]:
        # 重複を気にするのは、数える値（暑い値）だけ。全部を Firestore に書くと、無料枠（1日2万回）を超える
        if not first_time(j["key"]):
            log("INFO", msg="duplicate", key=j["key"])
            return ("", 204)
        log("ERROR", msg="hot", house=j["house"], device=r["device_id"], temp_c=r["temp_c"],
            measured_at=r["measured_at"], delay_s=j["delay_s"])
    return ("", 204)  # 失敗（例外）なら 500 になり、Pub/Sub が送り直す
