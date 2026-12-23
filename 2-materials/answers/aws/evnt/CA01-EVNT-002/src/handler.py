"""フォトリレー：原本が上がったら、サムネイルと表示用を作る（SQS → Lambda）。

1つのメッセージは、S3 のイベント通知1つ（ふつうは写真1枚）。
- ずっと失敗するもの（壊れた画像など）：状態を failed にして記録し、メッセージは終わりにする
- 一時的な失敗：batchItemFailures で返し、SQS にやり直してもらう（5回で DLQ）
"""

import datetime
import io
import json
import logging
import os
import re
import urllib.parse

import boto3
from botocore.exceptions import ClientError
from PIL import Image, ImageOps, UnidentifiedImageError

PUBLIC_BUCKET = os.environ.get("PUBLIC_BUCKET", "uitho-photo-public")
STATE_TABLE = os.environ.get("STATE_TABLE", "uitho-photo-state")
MAX_BYTES = int(os.environ.get("MAX_BYTES", str(20 * 1024 * 1024)))
SIZES = {"thumb": 320, "display": 1280}
KEY_RE = re.compile(r"^uploads/(?P<photo_id>[0-9a-f]{32})\.(?:jpg|jpeg|png)$")

# 解凍すると巨大になる画像（解凍爆弾）を、エラーとして止める上限
Image.MAX_IMAGE_PIXELS = 50_000_000

log = logging.getLogger()
log.setLevel(logging.INFO)
s3 = boto3.client("s3")
table = boto3.resource("dynamodb").Table(STATE_TABLE)


class Permanent(Exception):
    """何度やり直しても同じ結果になる失敗。"""


def taken_at(img):
    """Exif の撮影日時（DateTimeOriginal）。なければ None。捨てる前に読む。"""
    raw = img.getexif().get_ifd(0x8769).get(36867)
    try:
        return datetime.datetime.strptime(raw, "%Y:%m:%d %H:%M:%S").isoformat() if raw else None
    except (TypeError, ValueError):
        return None


def render(data):
    """原本のバイト列から、{名前: JPEG のバイト列} と撮影日時を作る。Exif は付けない。"""
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as e:
        raise Permanent(f"画像として読めない：{type(e).__name__}") from e
    if img.format not in ("JPEG", "PNG"):
        raise Permanent(f"対応していない形式：{img.format}")
    when = taken_at(img)
    img = ImageOps.exif_transpose(img).convert("RGB")  # 向きを画像に反映してから、情報を捨てる
    out = {}
    for name, size in SIZES.items():
        copy = img.copy()
        copy.thumbnail((size, size))
        buf = io.BytesIO()
        copy.save(buf, "JPEG", quality=85, optimize=True)  # exif を渡さないので、Exif は付かない
        out[name] = buf.getvalue()
    return out, when


def record(photo_id, status, **fields):
    """状態を、まだないときだけ書く。すでにあれば False（2回目の通知）。"""
    try:
        table.put_item(
            Item={"photo_id": photo_id, "status": status,
                  "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), **fields},
            ConditionExpression="attribute_not_exists(photo_id)",
        )
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def process(bucket, key):
    m = KEY_RE.match(key)
    if not m:
        log.info(json.dumps({"event": "skip", "reason": "key"}))
        return "skipped"
    photo_id = m["photo_id"]
    try:
        head = s3.head_object(Bucket=bucket, Key=key)
    except ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
            return "gone"  # 処理する前に消された。やり直しても無い
        raise
    try:
        if head["ContentLength"] > MAX_BYTES:
            raise Permanent("大きすぎる")
        images, when = render(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
    except Permanent as e:
        record(photo_id, "failed", reason=str(e))
        log.warning(json.dumps({"event": "failed", "photo_id": photo_id, "reason": str(e)}, ensure_ascii=False))
        return "failed"
    # 出力のキーは写真のIDで決まる。2回作っても、同じ場所に上書きされるだけ
    for name, body in images.items():
        s3.put_object(Bucket=PUBLIC_BUCKET, Key=f"{name}/{photo_id}.jpg", Body=body,
                      ContentType="image/jpeg", CacheControl="public, max-age=31536000, immutable")
    first = record(photo_id, "done", **({"taken_at": when} if when else {}))
    # first が True のときだけ、フィードに投稿する（ここでは投稿のかわりにログ）
    log.info(json.dumps({"event": "done" if first else "duplicate", "photo_id": photo_id}))
    return "done" if first else "duplicate"


def handler(event, context):
    failures = []
    for message in event["Records"]:
        try:
            body = json.loads(message["body"])
            if body.get("Event") == "s3:TestEvent":  # 通知を設定したときに1回届く確認用
                continue
            for r in body.get("Records", []):
                key = urllib.parse.unquote_plus(r["s3"]["object"]["key"])  # キーは URL の形で届く
                process(r["s3"]["bucket"]["name"], key)
        except Exception:
            log.exception("一時的な失敗。やり直してもらう")
            failures.append({"itemIdentifier": message["messageId"]})
    return {"batchItemFailures": failures}
