"""Kinesis → Lambda。暑すぎる値を数え、CloudWatch の指標（EMF）にする"""
import base64
import datetime as dt
import json
import os
import time

import boto3

from rules import BadReading, judge, parse

ddb = boto3.client("dynamodb")
TABLE = os.environ["SEEN_TABLE"]
NAMESPACE = "uitho/hinata"


def first_time(key: str) -> bool:
    """同じ値を2回数えない。初めてなら True（条件付きの書き込み）"""
    try:
        ddb.put_item(
            TableName=TABLE,
            Item={"k": {"S": key}, "expires": {"N": str(int(time.time()) + 86400)}},
            ConditionExpression="attribute_not_exists(k)",
        )
        return True
    except ddb.exceptions.ConditionalCheckFailedException:
        return False


def emit(house: str, counts: dict):
    """EMF：この形のログを書くと、CloudWatch が指標を作る（PutMetricData を呼ばない）"""
    print(json.dumps({
        "_aws": {
            "Timestamp": int(time.time() * 1000),  # 届いた時刻で数える。「いま」暑いかを知らせたい
            "CloudWatchMetrics": [{
                "Namespace": NAMESPACE,
                "Dimensions": [["House"], []],     # 棟ごとと、全体の両方
                "Metrics": [{"Name": k, "Unit": "Count"} for k in counts],
            }],
        },
        "House": house,
        **counts,
    }))


def handler(event, context):
    now = dt.datetime.now(dt.timezone.utc)
    failures, per_house = [], {}
    for rec in event["Records"]:
        seq_no = rec["kinesis"]["sequenceNumber"]
        try:
            r = parse(base64.b64decode(rec["kinesis"]["data"]))
        except BadReading as e:
            # 壊れた値は、何度読み直しても直らない。記録して先へ進む（流れを止めない）
            print(json.dumps({"level": "WARNING", "msg": "bad_reading", "reason": str(e), "seq_no": seq_no}))
            continue
        try:
            j = judge(r, now)
            c = per_house.setdefault(j["house"], {"HotReadings": 0, "Duplicates": 0, "LateReadings": 0})
            if j["late"]:
                c["LateReadings"] += 1
            elif j["hot"]:
                # 重複を気にするのは、数える値（暑い値）だけ。全部を表に書くと、月に900万回を超える
                if not first_time(j["key"]):
                    c["Duplicates"] += 1
                    continue
                c["HotReadings"] += 1
                print(json.dumps({"level": "ALERT", "msg": "hot", "device": r["device_id"], "temp_c": r["temp_c"],
                                  "measured_at": r["measured_at"], "delay_s": j["delay_s"]}, ensure_ascii=False))
        except Exception:
            # DynamoDB が一時的に使えないなど。この値から後を、もう一度読んでもらう
            failures.append({"itemIdentifier": seq_no})
            break
    for house, counts in per_house.items():
        emit(house, counts)
    return {"batchItemFailures": failures}
