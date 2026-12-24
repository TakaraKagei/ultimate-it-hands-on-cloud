"""こだまEC の API（AWS Lambda の入口）。API Gateway の HTTP API（ペイロード 2.0）から呼ばれる。

ログは1行の JSON で標準出力に出す。CloudWatch Logs に入り、Logs Insights で項目ごとに検索できる。
"""

import base64
import json

import shop


def lambda_handler(event, context):
    http = event.get("requestContext", {}).get("http", {})
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode()
    try:
        body = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        body = None
    code, res, log = shop.handle(http.get("method", "GET"), event.get("rawPath", "/"), body)
    log["request_id"] = context.aws_request_id
    print(json.dumps(log, ensure_ascii=False))
    return {"statusCode": code, "headers": {"Content-Type": "application/json; charset=utf-8"},
            "body": json.dumps(res, ensure_ascii=False)}
