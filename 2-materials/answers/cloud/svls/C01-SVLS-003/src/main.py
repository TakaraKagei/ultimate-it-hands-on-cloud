"""みどり川ハーフマラソン エントリー受付の API（Cloud Run functions・Firestore・Identity Platform）。

ルート（AWS 版と同じ）：
  POST   /entries      申し込む
  GET    /entries/me   自分の申し込みを見る
  DELETE /entries/me   取り消す
  GET    /slots        種目ごとの残り枠（ログイン不要）

Firestore の形：
  races/{race}/shards/{category}-{nn}   {category, capacity, remaining}   定員を分けて持つ枠
  races/{race}/entries/{uid}            申し込み（shard に、どの枠を使ったかを残す）
"""

import datetime
import hashlib
import json
import logging
import os
import random
import re
import time

import firebase_admin
import functions_framework
from firebase_admin import auth
from google.api_core import exceptions as gexc
from google.cloud import firestore
from google.cloud.firestore_v1 import aggregation
from google.cloud.firestore_v1.base_query import FieldFilter

RACE_ID = os.environ.get("RACE_ID", "2027")
RACE_DATE = datetime.date.fromisoformat(os.environ.get("RACE_DATE", "2027-03-14"))
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "90"))
CATEGORIES = ("half", "10k")
SHARD_TRIES = 4

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("entry")

# 実行環境（インスタンス）ごとに1回だけ作り、リクエストの間で使い回す
firebase_admin.initialize_app()
db = firestore.Client()
race = db.collection("races").document(RACE_ID)


def validate(body):
    if body.get("category") not in CATEGORIES:
        return "category は half か 10k"
    name = str(body.get("name", "")).strip()
    if not 1 <= len(name) <= 50:
        return "name は1〜50文字"
    try:
        born = datetime.date.fromisoformat(str(body.get("birthday", "")))
    except ValueError:
        return "birthday は YYYY-MM-DD"
    age = RACE_DATE.year - born.year - ((RACE_DATE.month, RACE_DATE.day) < (born.month, born.day))
    if age < 16 or age > 100:
        return "大会の日に16歳以上"
    if not re.fullmatch(r"0\d{1,4}-?\d{1,4}-?\d{3,4}", str(body.get("emergency", ""))):
        return "emergency は電話番号"
    return None


def public(entry):
    return {"category": entry["category"], "name": entry["name"], "created_at": entry["created_at"]}


def open_shards(category):
    """まだ空きのある枠の候補。トランザクションの外で読むので、少し古くてもよい（中で確かめ直す）。"""
    q = race.collection("shards").where(filter=FieldFilter("category", "==", category)).where(filter=FieldFilter("remaining", ">", 0))
    return [s.reference for s in q.limit(20).stream()]


@firestore.transactional
def claim(tx, entry_ref, shard_ref, entry):
    """申し込みがまだなく、枠に空きがあれば、申し込みを作って枠を1減らす。"""
    old = entry_ref.get(transaction=tx)
    if old.exists:
        return "exists", old.to_dict()
    shard = shard_ref.get(transaction=tx)
    if shard.get("remaining") <= 0:
        return "shard_full", None
    tx.update(shard_ref, {"remaining": firestore.Increment(-1)})
    tx.create(entry_ref, {**entry, "shard": shard_ref.id})
    return "created", entry


def apply(uid, body):
    error = validate(body)
    if error:
        return 400, {"error": error}
    category = body["category"]
    now = datetime.datetime.now(datetime.timezone.utc)
    entry = {
        "category": category,
        "name": body["name"].strip(),
        "birthday": body["birthday"],
        "emergency": body["emergency"],
        "created_at": now.isoformat(timespec="seconds"),
        # TTL のポリシーで、大会の90日後に消える
        "expires_at": datetime.datetime.combine(RACE_DATE, datetime.time(), datetime.timezone.utc) + datetime.timedelta(days=RETENTION_DAYS),
    }
    entry_ref = race.collection("entries").document(uid)
    for _ in range(SHARD_TRIES):
        candidates = open_shards(category)
        if not candidates:
            break
        result, data = claim(db.transaction(), entry_ref, random.choice(candidates), entry)
        if result == "created":
            return 201, {"entry": public(data)}
        if result == "exists":
            if data["category"] == category:
                return 200, {"entry": public(data), "already": True}
            return 409, {"error": "すでに別の種目に申し込んでいます"}
        # 選んだ枠が、読んだ後に埋まっていた。別の枠で試す
    old = entry_ref.get()
    if old.exists:
        data = old.to_dict()
        return (200, {"entry": public(data), "already": True}) if data["category"] == category else (409, {"error": "すでに別の種目に申し込んでいます"})
    return 409, {"error": "定員に達しました"}


def get_mine(uid):
    snap = race.collection("entries").document(uid).get()
    if not snap.exists:
        return 404, {"error": "申し込みはありません"}
    return 200, {"entry": public(snap.to_dict())}


@firestore.transactional
def release(tx, entry_ref):
    snap = entry_ref.get(transaction=tx)
    if not snap.exists:
        return None
    data = snap.to_dict()
    tx.delete(entry_ref)
    tx.update(race.collection("shards").document(data["shard"]), {"remaining": firestore.Increment(1)})
    return data["category"]


def cancel(uid):
    category = release(db.transaction(), race.collection("entries").document(uid))
    if category is None:
        return 404, {"error": "申し込みはありません"}
    return 200, {"cancelled": category}


def slots():
    out = {}
    for category in CATEGORIES:
        q = race.collection("shards").where(filter=FieldFilter("category", "==", category))
        result = aggregation.AggregationQuery(q).sum("remaining", alias="r").get()
        out[category] = int(result[0][0].value or 0)
    return 200, {"remaining": out}


def user_of(request):
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    try:
        return auth.verify_id_token(header.removeprefix("Bearer "))["uid"]
    except (auth.InvalidIdTokenError, auth.ExpiredIdTokenError, auth.RevokedIdTokenError, ValueError):
        return None


@functions_framework.http
def entry(request):
    started = time.monotonic()
    route = f"{request.method} {request.path}"
    uid = None
    try:
        if route == "GET /slots":
            status, body = slots()
        elif route in ("POST /entries", "GET /entries/me", "DELETE /entries/me"):
            uid = user_of(request)
            if not uid:
                status, body = 401, {"error": "ログインしてください"}
            elif route == "POST /entries":
                payload = request.get_json(silent=True)
                status, body = apply(uid, payload) if isinstance(payload, dict) else (400, {"error": "本文は JSON"})
            elif route == "GET /entries/me":
                status, body = get_mine(uid)
            else:
                status, body = cancel(uid)
        else:
            status, body = 404, {"error": "見つかりません"}
    except (gexc.Aborted, gexc.ResourceExhausted, gexc.ServiceUnavailable, gexc.DeadlineExceeded, ValueError) as e:
        # ValueError：トランザクションが、ぶつかり続けて決められた回数（5回）で確定できなかった
        if isinstance(e, ValueError) and "Failed to commit transaction" not in str(e):
            raise
        status, body = 503, {"error": "混み合っています。少し待ってから、もう一度送ってください"}
        log.warning(json.dumps({"event": "firestore_busy", "error": type(e).__name__}))
    # ログは Cloud Logging が読める JSON。個人情報は出さない
    log.info(json.dumps({
        "severity": "INFO",
        "route": route,
        "status": status,
        "latency_ms": round((time.monotonic() - started) * 1000),
        "user": hashlib.sha256(uid.encode()).hexdigest()[:12] if uid else None,
    }))
    return json.dumps(body, ensure_ascii=False), status, {"content-type": "application/json; charset=utf-8"}
