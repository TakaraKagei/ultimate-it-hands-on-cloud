"""あおば市 粗大ごみ収集の予約 API（Cloud Run functions・Firestore）。

ルート（AWS 版と同じ）：
  GET    /slots?date=YYYY-MM-DD      日付ごとの、5地区の残りの枠
  POST   /reservations               予約する（本文：date, area, items）
  GET    /reservations/{id}          予約を見る
  DELETE /reservations/{id}          取り消す（本文：cancel_code）

Firestore の形（名前付きのデータベース）：
  slots/{date}_{area}      date, area, capacity, reserved
  reservations/{id}        date, area, items, status, code_hash, created_at
"""

import datetime
import hashlib
import json
import logging
import os
import random
import secrets
import time

AREAS = ("north", "south", "east", "west", "center")
DATABASE = os.environ.get("DATABASE", "uitho-aoba")
MAX_TRIES = 6

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("aoba")


# ---- どのクラウドでも同じところ ----

def validate(body):
    """予約の本文を確かめる。よければ None、だめなら理由。"""
    if not isinstance(body, dict):
        return "本文は JSON のオブジェクト"
    try:
        datetime.date.fromisoformat(str(body.get("date")))
    except ValueError:
        return "date は YYYY-MM-DD"
    if body.get("area") not in AREAS:
        return "area は " + "・".join(AREAS)
    items = body.get("items")
    if not isinstance(items, int) or isinstance(items, bool) or not 1 <= items <= 5:
        return "items は 1〜5 の整数"
    return None


def new_ids():
    """受付番号と、取り消しの番号を作る（推測できない乱数）。"""
    return "R" + secrets.token_hex(5).upper(), secrets.token_urlsafe(9)


def code_hash(code):
    """取り消しの番号は、そのまま保存せず、ハッシュにして保存する。"""
    return hashlib.sha256(str(code).encode()).hexdigest()


def public(res):
    """予約のうち、見せてよい項目だけ。"""
    return {k: res[k] for k in ("id", "date", "area", "items", "status")}


def route(method, path, query, body, store):
    """リクエストを処理して (状態コード, 本文) を返す。store は保存先（DynamoStore など）。"""
    parts = [p for p in path.split("/") if p]
    if method == "GET" and parts == ["slots"]:
        date = (query or {}).get("date", "")
        try:
            datetime.date.fromisoformat(date)
        except ValueError:
            return 400, {"error": "date は YYYY-MM-DD"}
        return 200, {"date": date, "slots": store.slots(date)}
    if method == "POST" and parts == ["reservations"]:
        err = validate(body)
        if err:
            return 400, {"error": err}
        rid, code = new_ids()
        res = {"id": rid, "date": body["date"], "area": body["area"], "items": body["items"], "status": "active",
               "code_hash": code_hash(code), "created_at": datetime.datetime.now(datetime.UTC).isoformat()}
        result = store.reserve(res)
        if result == "full":
            return 409, {"error": "この日・地区の枠は、いっぱいです"}
        if result == "closed":
            return 409, {"error": "この日・地区は、まだ受け付けていません"}
        if result == "busy":
            return 503, {"error": "混み合っています。少し待ってから、もう一度送ってください"}
        return 201, {"id": rid, "cancel_code": code, "date": res["date"], "area": res["area"]}
    if len(parts) == 2 and parts[0] == "reservations":
        if method == "GET":
            res = store.get(parts[1])
            return (200, public(res)) if res else (404, {"error": "見つかりません"})
        if method == "DELETE":
            result = store.cancel(parts[1], code_hash((body or {}).get("cancel_code", "")))
            status = {"ok": 200, "not_found": 404, "forbidden": 403, "already": 409}[result]
            return status, {"result": result}
    return 404, {"error": "ルートがありません"}


# ---- Firestore に保存する ----

class FirestoreStore:
    def __init__(self, database=DATABASE, client=None):
        from google.cloud import firestore
        self.fs = firestore
        self.db = client or firestore.Client(database=database)

    def slots(self, date):
        from google.cloud.firestore_v1.base_query import FieldFilter
        docs = self.db.collection("slots").where(filter=FieldFilter("date", "==", date)).stream()
        rows = [{"area": d.get("area"), "remaining": d.get("capacity") - d.get("reserved")} for d in docs]
        return sorted(rows, key=lambda r: AREAS.index(r["area"]) if r["area"] in AREAS else 99)

    def reserve(self, res):
        """枠を読み、capacity 未満なら、枠の数を増やすことと予約を作ることを1つのトランザクションで。"""
        from google.api_core import exceptions as gexc
        slot_ref = self.db.collection("slots").document(f"{res['date']}_{res['area']}")
        res_ref = self.db.collection("reservations").document(res["id"])
        data = {k: v for k, v in res.items() if k != "id"}

        @self.fs.transactional
        def run(tx):
            snap = slot_ref.get(transaction=tx)
            if not snap.exists:
                return "closed"
            if snap.get("reserved") >= snap.get("capacity"):
                return "full"
            tx.update(slot_ref, {"reserved": self.fs.Increment(1)})
            tx.create(res_ref, data)
            return "ok"

        for attempt in range(MAX_TRIES):
            # 先に枠を読み、いっぱいなら書かずに返す（いっぱいになったあとの取り合いを減らす）
            snap = slot_ref.get()
            if not snap.exists:
                return "closed"
            if snap.get("reserved") >= snap.get("capacity"):
                return "full"
            try:
                # 取り合いになると、ライブラリがトランザクションをやり直す（既定は5回）
                return run(self.db.transaction())
            except (gexc.Aborted, gexc.Conflict, ValueError) as e:
                # 5回やり直しても通らなかった（ValueError: Failed to commit transaction）。少し待って、もう一度
                log.warning(json.dumps({"event": "retry", "attempt": attempt, "error": type(e).__name__}))
                time.sleep(random.uniform(0, 0.05 * 2 ** min(attempt, 4)))
        log.warning(json.dumps({"event": "busy"}))
        return "busy"

    def get(self, rid):
        snap = self.db.collection("reservations").document(rid).get()
        if not snap.exists:
            return None
        d = snap.to_dict()
        return {"id": rid, "date": d["date"], "area": d["area"], "items": d["items"], "status": d["status"],
                "code_hash": d["code_hash"]}

    def cancel(self, rid, hashed):
        """番号が合い、まだ取り消していないときだけ、状態を変えて枠を1つ戻す。"""
        res_ref = self.db.collection("reservations").document(rid)

        @self.fs.transactional
        def run(tx):
            snap = res_ref.get(transaction=tx)
            if not snap.exists:
                return "not_found"
            d = snap.to_dict()
            if d["code_hash"] != hashed:
                return "forbidden"
            if d["status"] != "active":
                return "already"
            tx.update(res_ref, {"status": "cancelled"})
            tx.update(self.db.collection("slots").document(f"{d['date']}_{d['area']}"), {"reserved": self.fs.Increment(-1)})
            return "ok"

        return run(self.db.transaction())


_store = None


def entry(request):
    """Cloud Run functions の入口（Flask のリクエスト）。保存先は、インスタンスごとに1つだけ作る。"""
    global _store
    if _store is None:
        _store = FirestoreStore()
    body = request.get_json(silent=True) if request.data else {}
    status, out = route(request.method, request.path, request.args.to_dict(), body, _store)
    log.info(json.dumps({"method": request.method, "path": request.path, "status": status}))
    return (json.dumps(out, ensure_ascii=False), status, {"content-type": "application/json; charset=utf-8"})
