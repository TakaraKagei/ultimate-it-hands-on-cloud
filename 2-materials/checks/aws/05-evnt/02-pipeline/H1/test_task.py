"""CA01-EVNT-002-H1 のチェック内容（画像の処理を、S3 と DynamoDB のまねっこ moto で確かめる）。"""

import importlib.util
import io
import json
import os
import sys
import uuid

import boto3
from moto import mock_aws
from PIL import Image

from helpers import TARGET

UP, PUB, TABLE = "uitho-photo-upload-test", "uitho-photo-public-test", "uitho-photo-state-test"
os.environ.update({
    "AWS_DEFAULT_REGION": "ap-northeast-1", "AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing",
    "PUBLIC_BUCKET": PUB, "STATE_TABLE": TABLE,
})


def load():
    path = TARGET / "src" / "handler.py"
    assert path.exists(), "src/handler.py を作ろう"
    spec = importlib.util.spec_from_file_location("handler_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["handler_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def setup():
    s3 = boto3.client("s3")
    for b in (UP, PUB):
        s3.create_bucket(Bucket=b, CreateBucketConfiguration={"LocationConstraint": "ap-northeast-1"})
    boto3.client("dynamodb").create_table(
        TableName=TABLE, BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": "photo_id", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "photo_id", "KeyType": "HASH"}],
    )
    return s3


def photo(w=2000, h=1500):
    """撮影日時と位置（GPS）の入った JPEG。"""
    img = Image.new("RGB", (w, h), (200, 120, 40))
    exif = Image.Exif()
    exif[0x0132] = "2026:08:15 19:30:00"
    exif.get_ifd(0x8769)[36867] = "2026:08:15 19:30:00"
    exif.get_ifd(0x8825).update({1: "N", 2: (35.0, 40.0, 12.0), 3: "E", 4: (139.0, 45.0, 30.0)})
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def upload(s3, body, photo_id=None, ext="jpg"):
    photo_id = photo_id or uuid.uuid4().hex
    key = f"uploads/{photo_id}.{ext}"
    s3.put_object(Bucket=UP, Key=key, Body=body)
    return photo_id, key


def message(key, mid=None):
    body = {"Records": [{"s3": {"bucket": {"name": UP}, "object": {"key": key}}}]}
    return {"messageId": mid or uuid.uuid4().hex, "body": json.dumps(body)}


def state(photo_id):
    return boto3.resource("dynamodb").Table(TABLE).get_item(Key={"photo_id": photo_id}).get("Item")


@mock_aws
def test_1_二つの大きさを作りExifを捨てる():
    s3, mod = setup(), load()
    pid, key = upload(s3, photo())
    res = mod.handler({"Records": [message(key)]}, None)
    assert res == {"batchItemFailures": []}, "うまくいったときは、batchItemFailures を空で返そう"
    for name, size in (("thumb", 320), ("display", 1280)):
        obj = s3.get_object(Bucket=PUB, Key=f"{name}/{pid}.jpg")
        assert obj.get("ContentType") == "image/jpeg", "ContentType を image/jpeg にしよう"
        img = Image.open(io.BytesIO(obj["Body"].read()))
        assert max(img.size) <= size and max(img.size) >= size - 1, f"{name} は長い辺 {size}px に（いまは {img.size}）"
        exif = img.getexif()
        assert not exif.get_ifd(0x8825) and not exif.get_ifd(0x8769) and len(exif) == 0, \
            f"{name} に Exif が残っている。位置（GPS）が分かってしまう（R3）"
    item = state(pid)
    assert item and item["status"] == "done", "状態の表に done を書こう"
    assert str(item.get("taken_at", "")).startswith("2026-08-15T19:30"), "撮影日時（taken_at）を、Exif を捨てる前に読んで残そう（R6）"


@mock_aws
def test_2_二回届いても一つ():
    s3, mod = setup(), load()
    pid, key = upload(s3, photo())
    first = mod.process(UP, key)
    second = mod.process(UP, key)
    assert first == "done" and second == "duplicate", "2回目の通知は duplicate と分かるようにしよう（条件付きの書き込み）"
    res = mod.handler({"Records": [message(key)]}, None)
    assert res == {"batchItemFailures": []}, "2回目の通知は失敗ではない。やり直させない"
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket=PUB).get("Contents", [])]
    assert sorted(keys) == sorted([f"thumb/{pid}.jpg", f"display/{pid}.jpg"]), "出力は写真のIDで決まる場所に1つずつ"


@mock_aws
def test_3_壊れた画像は記録して終わり():
    s3, mod = setup(), load()
    pid, key = upload(s3, b"\xff\xd8\xff\xe0 this is not a real jpeg")
    good_pid, good_key = upload(s3, photo())
    res = mod.handler({"Records": [message(key, "bad"), message(good_key, "good")]}, None)
    assert res == {"batchItemFailures": []}, "壊れた画像は、やり直しても壊れたまま。batchItemFailures に入れない"
    item = state(pid)
    assert item and item["status"] == "failed" and item.get("reason"), "壊れた画像は、状態を failed にして、理由を残そう"
    assert state(good_pid)["status"] == "done", "壊れた画像があっても、同じまとまりのほかの写真は処理しよう"


@mock_aws
def test_4_一時的な失敗はその写真だけやり直す():
    s3, mod = setup(), load()
    boto3.client("dynamodb").delete_table(TableName=TABLE)  # 書き込みが失敗する状態を作る
    _, key = upload(s3, photo())
    res = mod.handler({"Records": [message(key, "m-1")]}, None)
    assert res == {"batchItemFailures": [{"itemIdentifier": "m-1"}]}, \
        "一時的な失敗は、そのメッセージの ID を batchItemFailures で返して、やり直してもらおう"


@mock_aws
def test_5_通知の形():
    s3, mod = setup(), load()
    test_event = {"messageId": "t", "body": json.dumps({"Event": "s3:TestEvent", "Bucket": UP})}
    assert mod.handler({"Records": [test_event]}, None) == {"batchItemFailures": []}, \
        "通知を設定したときに届く s3:TestEvent は、何もせずに終わりにしよう"
    pid = uuid.uuid4().hex
    s3.put_object(Bucket=UP, Key=f"uploads/{pid}.jpg", Body=photo())
    msg = message(f"uploads%2F{pid}.jpg")
    assert mod.handler({"Records": [msg]}, None) == {"batchItemFailures": []}
    assert state(pid) and state(pid)["status"] == "done", "通知のキーは URL の形で届く。urllib.parse.unquote_plus で戻そう"
