"""CloudTrail の記録（S3 に置かれた .json.gz）から、だれが、どの写真を、いつ見たかを出す（CA01-SEC-003）。

使い方：python who_viewed.py 記録のバケット [さかのぼる時間（既定 24）]
"""

import gzip
import json
import sys
from datetime import datetime, timedelta, timezone

READ_EVENTS = {"GetObject"}


def who(identity):
    """userIdentity から、人が読める名前を作る。ロールなら「ロール名/セッション名」。"""
    t = identity.get("type")
    arn = identity.get("arn", "")
    if t == "AssumedRole":
        parts = arn.split("/")
        return f"role:{parts[1]}/{parts[2]}" if len(parts) >= 3 else arn
    if t == "IAMUser":
        return "user:" + identity.get("userName", arn.split("/")[-1])
    if t == "AWSAccount" and identity.get("accountId") == "anonymous":
        return "anonymous"  # 署名のない（だれか分からない）アクセス
    if t == "AWSService":
        return "service:" + identity.get("invokedBy", "")
    return f"{t}:{arn}"


def views(records):
    """記録のリストから、写真を読んだ（読もうとした）ものだけを、時刻の順に取り出す。"""
    out = []
    for r in records:
        if r.get("eventSource") != "s3.amazonaws.com" or r.get("eventName") not in READ_EVENTS:
            continue
        p = r.get("requestParameters") or {}
        out.append({"time": r["eventTime"], "who": who(r.get("userIdentity", {})), "key": p.get("key"),
                    "ok": "errorCode" not in r, "error": r.get("errorCode"), "ip": r.get("sourceIPAddress")})
    return sorted(out, key=lambda v: v["time"])


def summary(vs):
    """だれが、何枚の写真を、何回見たか。失敗した回数も。"""
    s = {}
    for v in vs:
        x = s.setdefault(v["who"], {"keys": set(), "ok": 0, "denied": 0})
        x["keys"].add(v["key"])
        x["ok" if v["ok"] else "denied"] += 1
    return {k: {"photos": len(v["keys"]), "ok": v["ok"], "denied": v["denied"]} for k, v in s.items()}


def load(bucket, hours):
    import boto3

    s3 = boto3.client("s3")
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    records = []
    for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix="AWSLogs/"):
        for o in page.get("Contents", []):
            if o["LastModified"] >= since and o["Key"].endswith(".json.gz"):
                body = s3.get_object(Bucket=bucket, Key=o["Key"])["Body"].read()
                records += json.loads(gzip.decompress(body)).get("Records", [])
    return records


def main(argv=None):
    argv = argv or sys.argv[1:]
    vs = views(load(argv[0], int(argv[1]) if len(argv) > 1 else 24))
    for v in vs:
        print(f"{v['time']}  {'OK  ' if v['ok'] else v['error']:<13}{v['who']:<45}{v['key']}")
    for k, v in summary(vs).items():
        print(f"{k}: 写真 {v['photos']} 枚、見た {v['ok']} 回、断られた {v['denied']} 回")


if __name__ == "__main__":
    main()
