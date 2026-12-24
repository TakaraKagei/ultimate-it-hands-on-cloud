"""あおば内科クリニックの予約アプリ（CA01-SEC-002）。

event の action で、することを選ぶ。
  reserve      ：予約（症状のメモを含む）を DynamoDB に書く
  upload_photo ：保険証の写真（ここでは文字列）を S3 に置く
  photo_url    ：写真を見るための、期限付きの署名付き URL を作る（既定 300 秒）
  sms_key      ：SMS の API キーを読む。値は返さず、どの版を使っているかだけを返す
"""

import json
import os
import time
import uuid

import boto3
from botocore.config import Config

REGION = os.environ.get("AWS_REGION", "ap-northeast-1")
# 署名付き URL は、リージョンの入口（s3.ap-northeast-1.amazonaws.com）で作る。
# 入口を指定しないと s3.amazonaws.com で作られ、us-east-1 として署名がずれて 400 になった
s3 = boto3.client("s3", region_name=REGION, endpoint_url=f"https://s3.{REGION}.amazonaws.com",
                  config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}))
ddb = boto3.client("dynamodb")
sm = boto3.client("secretsmanager")

_cache = {"value": None, "version": None, "at": 0.0}


def sms_key(now=None):
    """秘密の値を、CACHE_SECS のあいだ覚えておく。毎回読むと、遅くなり、費用もかかる。"""
    now = now or time.time()
    if _cache["value"] is None or now - _cache["at"] > int(os.environ.get("CACHE_SECS", "300")):
        r = sm.get_secret_value(SecretId=os.environ["SECRET_ID"])
        _cache.update(value=json.loads(r["SecretString"])["api_key"], version=r["VersionId"], at=now)
        return _cache["value"], _cache["version"], False
    return _cache["value"], _cache["version"], True


def handler(event, context):
    a = event.get("action")
    if a == "reserve":
        rid = str(uuid.uuid4())
        ddb.put_item(TableName=os.environ["TABLE"], Item={
            "id": {"S": rid}, "name": {"S": event["name"]}, "symptom": {"S": event.get("symptom", "")}})
        return {"id": rid}
    if a == "upload_photo":
        key = f"photos/{event['id']}.txt"
        s3.put_object(Bucket=os.environ["BUCKET"], Key=key, Body=event.get("body", "photo").encode())
        return {"key": key}
    if a == "photo_url":
        url = s3.generate_presigned_url("get_object", Params={"Bucket": os.environ["BUCKET"], "Key": event["key"]},
                                        ExpiresIn=int(event.get("expires", 300)))
        return {"url": url}
    if a == "sms_key":
        value, version, cached = sms_key()
        return {"version": version, "cached": cached, "looks_valid": value.startswith("sk-")}
    return {"error": f"unknown action {a}"}
