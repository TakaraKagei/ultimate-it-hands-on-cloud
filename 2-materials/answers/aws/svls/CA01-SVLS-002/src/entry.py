"""みどり川ハーフマラソン エントリー受付の API（AWS Lambda・API Gateway HTTP API のペイロード 2.0）。

ルート：
  POST   /entries      申し込む（本文：category, name, birthday, emergency）
  GET    /entries/me   自分の申し込みを見る
  DELETE /entries/me   取り消す
  GET    /slots        種目ごとの残り枠（ログイン不要）

会員の ID は、API Gateway の JWT オーソライザーが確かめたトークンの sub から取る。
"""

import base64
import datetime
import hashlib
import json
import logging
import os
import random
import re
import time

import boto3
from botocore.exceptions import ClientError

TABLE = os.environ.get("TABLE", "uitho-entry")
RACE_ID = os.environ.get("RACE_ID", "2027")
RACE_DATE = datetime.date.fromisoformat(os.environ.get("RACE_DATE", "2027-03-14"))
RETENTION_DAYS = int(os.environ.get("RETENTION_DAYS", "90"))
CATEGORIES = ("half", "10k")
MAX_RETRIES = 5

log = logging.getLogger()
log.setLevel(logging.INFO)

_client = None


def ddb():
    """DynamoDB のクライアントを、実行環境ごとに1つだけ作る（呼ばれるたびに作らない）。"""
    global _client
    if _client is None:
        _client = boto3.client("dynamodb")
    return _client


def entry_key(user_id):
    return {"pk": {"S": f"ENTRY#{user_id}"}, "sk": {"S": f"RACE#{RACE_ID}"}}


def counter_key(category):
    return {"pk": {"S": f"RACE#{RACE_ID}"}, "sk": {"S": f"CAT#{category}"}}


def response(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8"},
        "body": json.dumps(body, ensure_ascii=False),
    }


def validate(body):
    """申し込みの内容を確かめ、問題があればそのメッセージを返す。"""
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


def from_item(item):
    return {
        "category": item["category"]["S"],
        "name": item["name"]["S"],
        "created_at": item["created_at"]["S"],
    }


def apply(user_id, body):
    error = validate(body)
    if error:
        return 400, {"error": error}
    category = body["category"]
    now = datetime.datetime.now(datetime.timezone.utc)
    expires = datetime.datetime.combine(RACE_DATE, datetime.time(), datetime.timezone.utc) + datetime.timedelta(days=RETENTION_DAYS)
    item = {
        **entry_key(user_id),
        "category": {"S": category},
        "name": {"S": body["name"].strip()},
        "birthday": {"S": body["birthday"]},
        "emergency": {"S": body["emergency"]},
        "created_at": {"S": now.isoformat(timespec="seconds")},
        "expires_at": {"N": str(int(expires.timestamp()))},
    }
    for attempt in range(MAX_RETRIES):
        try:
            # 申し込みを作る と 定員を数える を、1つの取引で。どちらかの条件が外れたら、両方とも行わない
            ddb().transact_write_items(TransactItems=[
                {"Put": {
                    "TableName": TABLE,
                    "Item": item,
                    "ConditionExpression": "attribute_not_exists(pk)",
                    "ReturnValuesOnConditionCheckFailure": "ALL_OLD",
                }},
                {"Update": {
                    "TableName": TABLE,
                    "Key": counter_key(category),
                    "UpdateExpression": "SET entered = entered + :one",
                    # capacity は DynamoDB の予約語なので、そのままは書けない（#cap と名前を置き換える）
                    "ConditionExpression": "entered < #cap",
                    "ExpressionAttributeNames": {"#cap": "capacity"},
                    "ExpressionAttributeValues": {":one": {"N": "1"}},
                }},
            ])
            return 201, {"entry": from_item(item)}
        except ClientError as e:
            if e.response["Error"]["Code"] != "TransactionCanceledException":
                raise
            reasons = e.response.get("CancellationReasons") or [{}, {}]
            codes = [r.get("Code") for r in reasons]
            if codes[0] == "ConditionalCheckFailed":
                old = reasons[0].get("Item") or ddb().get_item(TableName=TABLE, Key=entry_key(user_id), ConsistentRead=True).get("Item")
                if old and old["category"]["S"] == category:
                    return 200, {"entry": from_item(old), "already": True}  # 連打・やり直しは、同じ結果を返す
                return 409, {"error": "すでに別の種目に申し込んでいます"}
            if len(codes) > 1 and codes[1] == "ConditionalCheckFailed":
                return 409, {"error": "定員に達しました"}
            if "TransactionConflict" in codes:
                time.sleep(min(0.05 * 2 ** attempt, 0.8) * random.random())  # ほかの取引とぶつかった。少し待ってやり直す
                continue
            raise
    return 503, {"error": "混み合っています。少し待ってから、もう一度送ってください"}


def get_mine(user_id):
    item = ddb().get_item(TableName=TABLE, Key=entry_key(user_id), ConsistentRead=True).get("Item")
    if not item:
        return 404, {"error": "申し込みはありません"}
    return 200, {"entry": from_item(item)}


def cancel(user_id):
    item = ddb().get_item(TableName=TABLE, Key=entry_key(user_id), ConsistentRead=True).get("Item")
    if not item:
        return 404, {"error": "申し込みはありません"}
    category = item["category"]["S"]
    try:
        ddb().transact_write_items(TransactItems=[
            {"Delete": {
                "TableName": TABLE,
                "Key": entry_key(user_id),
                "ConditionExpression": "category = :cat",
                "ExpressionAttributeValues": {":cat": {"S": category}},
            }},
            {"Update": {
                "TableName": TABLE,
                "Key": counter_key(category),
                "UpdateExpression": "SET entered = entered - :one",
                "ConditionExpression": "entered > :zero",
                "ExpressionAttributeValues": {":one": {"N": "1"}, ":zero": {"N": "0"}},
            }},
        ])
    except ClientError as e:
        if e.response["Error"]["Code"] == "TransactionCanceledException":
            return 409, {"error": "ほかの操作と重なりました。もう一度試してください"}
        raise
    return 200, {"cancelled": category}


def slots():
    keys = [counter_key(c) for c in CATEGORIES]
    items = ddb().batch_get_item(RequestItems={TABLE: {"Keys": keys}})["Responses"].get(TABLE, [])
    out = {}
    for it in items:
        cat = it["sk"]["S"].removeprefix("CAT#")
        out[cat] = max(0, int(it["capacity"]["N"]) - int(it["entered"]["N"]))
    return 200, {"remaining": out}


def handler(event, context):
    started = time.monotonic()
    route = event.get("routeKey", "")
    claims = (((event.get("requestContext") or {}).get("authorizer") or {}).get("jwt") or {}).get("claims") or {}
    user_id = claims.get("sub")
    try:
        if route == "GET /slots":
            status, body = slots()
        elif not user_id:
            status, body = 401, {"error": "ログインしてください"}
        elif route == "POST /entries":
            raw = event.get("body") or "{}"
            if event.get("isBase64Encoded"):
                raw = base64.b64decode(raw).decode()
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError:
                payload = None
            status, body = apply(user_id, payload) if isinstance(payload, dict) else (400, {"error": "本文は JSON"})
        elif route == "GET /entries/me":
            status, body = get_mine(user_id)
        elif route == "DELETE /entries/me":
            status, body = cancel(user_id)
        else:
            status, body = 404, {"error": "見つかりません"}
    except ClientError as e:
        code = e.response["Error"]["Code"]
        throttled = code in ("ProvisionedThroughputExceededException", "ThrottlingException", "RequestLimitExceeded")
        status, body = (503 if throttled else 500), {"error": "一時的に使えません"}
        log.error(json.dumps({"event": "ddb_error", "code": code}))
    # ログに個人情報（氏名・生年月日・連絡先）は出さない。会員はハッシュの先頭だけ
    log.info(json.dumps({
        "route": route,
        "status": status,
        "latency_ms": round((time.monotonic() - started) * 1000),
        "user": hashlib.sha256(user_id.encode()).hexdigest()[:12] if user_id else None,
    }))
    return response(status, body)
