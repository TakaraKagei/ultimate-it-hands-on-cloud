"""フォトリレー（Google Cloud）：原本が上がったら、サムネイルと表示用を作る。

Cloud Storage → Eventarc（Pub/Sub）→ Cloud Run。
- 2xx を返すと、イベントは終わり（ack）
- それ以外（例外で 500）を返すと、Pub/Sub が少し後にやり直す。決めた回数でデッドレターのトピックへ
"""

import datetime
import io
import json
import logging
import os
import re

import functions_framework
from google.api_core import exceptions as gexc
from google.cloud import firestore, storage
from PIL import Image, ImageOps, UnidentifiedImageError

PUBLIC_BUCKET = os.environ.get("PUBLIC_BUCKET", "uitho-photo-public")
MAX_BYTES = int(os.environ.get("MAX_BYTES", str(20 * 1024 * 1024)))
SIZES = {"thumb": 320, "display": 1280}
KEY_RE = re.compile(r"^uploads/(?P<photo_id>[0-9a-f]{32})\.(?:jpg|jpeg|png)$")
Image.MAX_IMAGE_PIXELS = 50_000_000

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger("resize")
gcs = storage.Client()
db = firestore.Client()


class Permanent(Exception):
    """何度やり直しても同じ結果になる失敗。"""


def taken_at(img):
    raw = img.getexif().get_ifd(0x8769).get(36867)
    try:
        return datetime.datetime.strptime(raw, "%Y:%m:%d %H:%M:%S").isoformat() if raw else None
    except (TypeError, ValueError):
        return None


def render(data):
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as e:
        raise Permanent(f"画像として読めない：{type(e).__name__}") from e
    if img.format not in ("JPEG", "PNG"):
        raise Permanent(f"対応していない形式：{img.format}")
    when = taken_at(img)
    img = ImageOps.exif_transpose(img).convert("RGB")
    out = {}
    for name, size in SIZES.items():
        copy = img.copy()
        copy.thumbnail((size, size))
        buf = io.BytesIO()
        copy.save(buf, "JPEG", quality=85, optimize=True)
        out[name] = buf.getvalue()
    return out, when


def record(photo_id, status, **fields):
    """まだないときだけ作る。すでにあれば False（2回目のイベント）。"""
    try:
        db.collection("photos").document(photo_id).create(
            {"status": status, "updated_at": firestore.SERVER_TIMESTAMP, **fields})
        return True
    except gexc.AlreadyExists:
        return False


def process(bucket, name, size):
    m = KEY_RE.match(name)
    if not m:
        log.info(json.dumps({"event": "skip", "reason": "key"}))
        return "skipped"
    photo_id = m["photo_id"]
    try:
        if int(size) > MAX_BYTES:
            raise Permanent("大きすぎる")
        try:
            data = gcs.bucket(bucket).blob(name).download_as_bytes()
        except gexc.NotFound:
            return "gone"
        images, when = render(data)
    except Permanent as e:
        record(photo_id, "failed", reason=str(e))
        log.warning(json.dumps({"severity": "WARNING", "event": "failed", "photo_id": photo_id, "reason": str(e)}, ensure_ascii=False))
        return "failed"
    out = gcs.bucket(PUBLIC_BUCKET)
    for key, body in images.items():
        blob = out.blob(f"{key}/{photo_id}.jpg")
        blob.cache_control = "public, max-age=31536000, immutable"
        blob.upload_from_string(body, content_type="image/jpeg")
    first = record(photo_id, "done", **({"taken_at": when} if when else {}))
    log.info(json.dumps({"event": "done" if first else "duplicate", "photo_id": photo_id}))
    return "done" if first else "duplicate"


@functions_framework.cloud_event
def resize(cloud_event):
    """例外を外に出すと 500 になり、Pub/Sub がやり直す（一時的な失敗）。"""
    data = cloud_event.data
    process(data["bucket"], data["name"], data.get("size", 0))
