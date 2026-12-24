"""CA01-CAP-002-H1 のチェック内容（予約の API。DynamoDB のまねっこ moto で確かめる）。"""

import importlib.util
import json
import os
import sys

import boto3
from moto import mock_aws

from helpers import TARGET

TABLE = "uitho-aoba-test"
os.environ.update({"AWS_DEFAULT_REGION": "ap-northeast-1", "AWS_ACCESS_KEY_ID": "testing",
                   "AWS_SECRET_ACCESS_KEY": "testing", "TABLE": TABLE})


def load():
    path = TARGET / "src" / "app.py"
    assert path.exists(), "src/app.py を作ろう"
    spec = importlib.util.spec_from_file_location("cap_app_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["cap_app_under_test"] = mod
    spec.loader.exec_module(mod)
    mod._store = None
    return mod


def setup(capacity=2):
    ddb = boto3.client("dynamodb")
    ddb.create_table(TableName=TABLE, BillingMode="PAY_PER_REQUEST",
                     AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
                     KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
    for area in ("north", "south", "east", "west", "center"):
        ddb.put_item(TableName=TABLE, Item={"pk": {"S": "SLOT#2028-04-03"}, "sk": {"S": f"AREA#{area}"},
                                            "capacity": {"N": str(capacity)}, "reserved": {"N": "0"}})
    return ddb


def call(mod, method, path, body=None, query=None):
    event = {"rawPath": path, "routeKey": f"{method} {path}", "requestContext": {"http": {"method": method}},
             "queryStringParameters": query}
    if body is not None:
        event["body"] = json.dumps(body)
    res = mod.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


def test_1_本文を確かめる():
    m = load()
    assert m.validate({"date": "2028-04-03", "area": "north", "items": 3}) is None
    for bad in ({"date": "4/3", "area": "north", "items": 1}, {"date": "2028-04-03", "area": "x", "items": 1},
                {"date": "2028-04-03", "area": "north", "items": 6}, {"date": "2028-04-03", "area": "north", "items": True}, []):
        assert m.validate(bad), f"{bad} はだめ"
    assert m.code_hash("abc") != "abc" and len(m.code_hash("abc")) == 64, "取り消しの番号は sha256 のハッシュで保存"


@mock_aws
def test_2_予約と枠():
    m = load()
    setup(capacity=2)
    st, body = call(m, "POST", "/reservations", {"date": "2028-04-03", "area": "north", "items": 1})
    assert st == 201 and body["id"] and body["cancel_code"], "201 で受付番号と取り消しの番号"
    call(m, "POST", "/reservations", {"date": "2028-04-03", "area": "north", "items": 1})
    st, _ = call(m, "POST", "/reservations", {"date": "2028-04-03", "area": "north", "items": 1})
    assert st == 409, "枠（2）を超えたら 409。capacity は DynamoDB の予約語なので、名前を置き換えて書く"
    st, _ = call(m, "POST", "/reservations", {"date": "2028-05-01", "area": "north", "items": 1})
    assert st == 409, "枠のない日は 409"
    st, body = call(m, "GET", "/slots", query={"date": "2028-04-03"})
    rem = {s["area"]: s["remaining"] for s in body["slots"]}
    assert st == 200 and rem["north"] == 0 and rem["south"] == 2, f"残りの枠（{rem}）"


@mock_aws
def test_3_見る・取り消す():
    m = load()
    ddb = setup()
    _, made = call(m, "POST", "/reservations", {"date": "2028-04-03", "area": "east", "items": 2})
    st, body = call(m, "GET", f"/reservations/{made['id']}")
    assert st == 200 and body == {"id": made["id"], "date": "2028-04-03", "area": "east", "items": 2, "status": "active"}, \
        "見せるのは id・date・area・items・status だけ（code_hash は見せない）"
    assert call(m, "DELETE", f"/reservations/{made['id']}", {"cancel_code": "wrong"})[0] == 403, "番号が違えば 403"
    assert call(m, "DELETE", f"/reservations/{made['id']}", {"cancel_code": made["cancel_code"]})[0] == 200
    assert call(m, "DELETE", f"/reservations/{made['id']}", {"cancel_code": made["cancel_code"]})[0] == 409, "2回目は 409"
    assert call(m, "GET", "/reservations/RNOPE")[0] == 404
    slot = ddb.get_item(TableName=TABLE, Key={"pk": {"S": "SLOT#2028-04-03"}, "sk": {"S": "AREA#east"}})["Item"]
    assert slot["reserved"]["N"] == "0", "取り消したら、枠を1つ戻す"


@mock_aws
def test_4_個人の情報を持たない():
    m = load()
    ddb = setup()
    call(m, "POST", "/reservations", {"date": "2028-04-03", "area": "west", "items": 1, "name": "あおば 花子"})
    items = ddb.scan(TableName=TABLE)["Items"]
    res = [i for i in items if i["pk"]["S"].startswith("RES#")][0]
    assert "name" not in res and "cancel_code" not in res, "名前や取り消しの番号そのものは保存しない"
    assert call(m, "GET", "/nope")[0] == 404, "ないルートは 404"
