"""あおば市 粗大ごみ収集の予約 API（AWS Lambda・API Gateway HTTP API のペイロード 2.0）。

ルート：
  GET    /slots?date=YYYY-MM-DD      日付ごとの、5地区の残りの枠
  POST   /reservations               予約する（本文：date, area, items）
  GET    /reservations/{id}          予約を見る
  DELETE /reservations/{id}          取り消す（本文：cancel_code）

DynamoDB の形（1つの表）：
  枠    pk=SLOT#<date>  sk=AREA#<area>  capacity, reserved
  予約  pk=RES#<id>     sk=RES          date, area, items, status, code_hash, created_at
"""

import base64
import datetime
import hashlib
import json
import logging
import os
import random
import secrets
import time

AREAS = ("north", "south", "east", "west", "center")
TABLE = os.environ.get("TABLE", "uitho-aoba")
MAX_TRIES = 8

log = logging.getLogger()
log.setLevel(logging.INFO)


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


# ---- DynamoDB に保存する ----

class DynamoStore:
    def __init__(self, table=TABLE, client=None):
        import boto3
        self.table = table
        self.ddb = client or boto3.client("dynamodb")

    def slots(self, date):
        out = self.ddb.query(TableName=self.table, ConsistentRead=True,
                             KeyConditionExpression="pk = :p", ExpressionAttributeValues={":p": {"S": f"SLOT#{date}"}})
        rows = [{"area": i["sk"]["S"].removeprefix("AREA#"),
                 "remaining": int(i["capacity"]["N"]) - int(i["reserved"]["N"])} for i in out["Items"]]
        return sorted(rows, key=lambda r: AREAS.index(r["area"]) if r["area"] in AREAS else 99)

    def reserve(self, res):
        """枠の数を増やすことと予約を作ることを、1つのトランザクションで。枠が capacity 未満のときだけ通る。"""
        item = {"pk": {"S": f"RES#{res['id']}"}, "sk": {"S": "RES"}, "date": {"S": res["date"]},
                "area": {"S": res["area"]}, "items": {"N": str(res["items"])}, "status": {"S": res["status"]},
                "code_hash": {"S": res["code_hash"]}, "created_at": {"S": res["created_at"]}}
        key = {"pk": {"S": f"SLOT#{res['date']}"}, "sk": {"S": f"AREA#{res['area']}"}}
        for attempt in range(MAX_TRIES):
            # 先に枠を読み、いっぱいなら書かずに返す（いっぱいになったあとの書き込みの取り合いを減らす）
            slot = self.ddb.get_item(TableName=self.table, Key=key, ConsistentRead=True).get("Item")
            if not slot:
                return "closed"
            if int(slot["reserved"]["N"]) >= int(slot["capacity"]["N"]):
                return "full"
            result = self._try_reserve(res, item)
            if result != "conflict":
                return result
            # 同じ枠を同時に書くと TransactionConflict になる。少し待って、やり直す
            time.sleep(random.uniform(0, 0.05 * 2 ** min(attempt, 4)))
        return "busy"

    def _try_reserve(self, res, item):
        from botocore.exceptions import ClientError
        try:
            self.ddb.transact_write_items(TransactItems=[
                {"Update": {"TableName": self.table,
                            "Key": {"pk": {"S": f"SLOT#{res['date']}"}, "sk": {"S": f"AREA#{res['area']}"}},
                            # capacity は DynamoDB の予約語なので、#cap と書いて名前を渡す
                            "UpdateExpression": "SET reserved = reserved + :one",
                            "ConditionExpression": "attribute_exists(pk) AND reserved < #cap",
                            "ExpressionAttributeNames": {"#cap": "capacity"},
                            "ExpressionAttributeValues": {":one": {"N": "1"}},
                            "ReturnValuesOnConditionCheckFailure": "ALL_OLD"}},
                {"Put": {"TableName": self.table, "Item": item, "ConditionExpression": "attribute_not_exists(pk)"}},
            ])
            return "ok"
        except ClientError as e:
            if e.response["Error"]["Code"] != "TransactionCanceledException":
                raise
            reasons = e.response.get("CancellationReasons", [{}])
            first = reasons[0]
            if first.get("Code") == "ConditionalCheckFailed":
                return "full" if first.get("Item") else "closed"
            if any(r.get("Code") == "TransactionConflict" for r in reasons):
                return "conflict"
            raise

    def get(self, rid):
        out = self.ddb.get_item(TableName=self.table, Key={"pk": {"S": f"RES#{rid}"}, "sk": {"S": "RES"}})
        i = out.get("Item")
        if not i:
            return None
        return {"id": rid, "date": i["date"]["S"], "area": i["area"]["S"], "items": int(i["items"]["N"]),
                "status": i["status"]["S"], "code_hash": i["code_hash"]["S"]}

    def cancel(self, rid, hashed, tries=MAX_TRIES):
        """番号が合い、まだ取り消していないときだけ、状態を変えて枠を1つ戻す。"""
        from botocore.exceptions import ClientError
        res = self.get(rid)
        if not res:
            return "not_found"
        if res["code_hash"] != hashed:
            return "forbidden"
        if res["status"] != "active":
            return "already"
        try:
            self.ddb.transact_write_items(TransactItems=[
                {"Update": {"TableName": self.table, "Key": {"pk": {"S": f"RES#{rid}"}, "sk": {"S": "RES"}},
                            "UpdateExpression": "SET #s = :c",
                            "ConditionExpression": "#s = :a AND code_hash = :h",
                            "ExpressionAttributeNames": {"#s": "status"},
                            "ExpressionAttributeValues": {":c": {"S": "cancelled"}, ":a": {"S": "active"}, ":h": {"S": hashed}}}},
                {"Update": {"TableName": self.table,
                            "Key": {"pk": {"S": f"SLOT#{res['date']}"}, "sk": {"S": f"AREA#{res['area']}"}},
                            "UpdateExpression": "SET reserved = reserved - :one",
                            "ConditionExpression": "reserved > :zero",
                            "ExpressionAttributeValues": {":one": {"N": "1"}, ":zero": {"N": "0"}}}},
            ])
            return "ok"
        except ClientError as e:
            if e.response["Error"]["Code"] != "TransactionCanceledException":
                raise
            reasons = e.response.get("CancellationReasons", [])
            if any(r.get("Code") == "TransactionConflict" for r in reasons) and tries > 1:
                time.sleep(random.uniform(0, 0.1))
                return self.cancel(rid, hashed, tries - 1)
            return "already"


_store = None


def handler(event, context):
    """Lambda の入口。保存先は、実行環境ごとに1つだけ作る。"""
    global _store
    if _store is None:
        _store = DynamoStore()
    http = event["requestContext"]["http"]
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode()
    try:
        body = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        body = None
    status, out = route(http["method"], event.get("rawPath", "/"), event.get("queryStringParameters"), body, _store)
    log.info(json.dumps({"method": http["method"], "path": event.get("routeKey"), "status": status}))
    return {"statusCode": status, "headers": {"content-type": "application/json; charset=utf-8"},
            "body": json.dumps(out, ensure_ascii=False)}
