"""CA01-SVLS-002-H1 のチェック内容（申し込みの処理を、DynamoDB のまねっこ moto で確かめる）。"""

import importlib.util
import json
import os
import re
import sys

import boto3
from moto import mock_aws

from helpers import TARGET, read

TABLE = "uitho-entry-test"
os.environ.update({
    "AWS_DEFAULT_REGION": "ap-northeast-1", "AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing",
    "TABLE": TABLE, "RACE_ID": "2027", "RACE_DATE": "2027-03-14",
})


def load():
    path = TARGET / "src" / "entry.py"
    assert path.exists(), "src/entry.py を作ろう"
    spec = importlib.util.spec_from_file_location("entry_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["entry_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


def setup(capacity=2):
    ddb = boto3.client("dynamodb")
    ddb.create_table(
        TableName=TABLE, BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
    )
    for cat in ("half", "10k"):
        ddb.put_item(TableName=TABLE, Item={
            "pk": {"S": "RACE#2027"}, "sk": {"S": f"CAT#{cat}"},
            "capacity": {"N": str(capacity)}, "entered": {"N": "0"},
        })
    return ddb


def call(mod, route, user=None, body=None):
    event = {"routeKey": route, "requestContext": {}}
    if user:
        event["requestContext"]["authorizer"] = {"jwt": {"claims": {"sub": user}}}
    if body is not None:
        event["body"] = json.dumps(body)
    res = mod.handler(event, None)
    return res["statusCode"], json.loads(res["body"])


def form(category="half", **kw):
    return {"category": category, "name": "みどり 太郎", "birthday": "1990-05-01", "emergency": "090-1234-5678", **kw}


def entered(ddb, cat="half"):
    it = ddb.get_item(TableName=TABLE, Key={"pk": {"S": "RACE#2027"}, "sk": {"S": f"CAT#{cat}"}})["Item"]
    return int(it["entered"]["N"])


@mock_aws
def test_1_申し込みと二重の防止():
    ddb, mod = setup(), load()
    status, body = call(mod, "POST /entries", "u1", form())
    assert status == 201, f"はじめての申し込みは 201（今は {status} {body}）"
    assert entered(ddb) == 1, "申し込むと、種目の entered が1増える"
    status, body = call(mod, "POST /entries", "u1", form())
    assert status == 200 and body.get("entry", {}).get("category") == "half", \
        "同じ人が同じ種目で送り直したら、200 で、すでにある申し込みを返そう（連打しても困らない）"
    assert entered(ddb) == 1, "送り直しで、entered を増やさない"
    status, _ = call(mod, "POST /entries", "u1", form("10k"))
    assert status == 409 and entered(ddb, "10k") == 0, "別の種目への申し込みは 409。10k の entered も増やさない"


@mock_aws
def test_2_定員を超えない():
    ddb, mod = setup(capacity=2), load()
    results = [call(mod, "POST /entries", f"u{i}", form())[0] for i in range(5)]
    assert results.count(201) == 2 and entered(ddb) == 2, f"定員2なら、2人だけ 201（今は {results}）"
    assert all(s == 409 for s in results[2:]), "定員に達した後は 409"
    status, _ = call(mod, "POST /entries", "u9", form("10k"))
    assert status == 201, "ほかの種目は、まだ申し込める"


@mock_aws
def test_3_会員はトークンから():
    ddb, mod = setup(), load()
    status, _ = call(mod, "POST /entries", None, form())
    assert status == 401, "トークンの sub がなければ 401"
    status, _ = call(mod, "POST /entries", "u1", form(user_id="u2"))
    assert status == 201
    assert call(mod, "GET /entries/me", "u2")[0] == 404, "本文の user_id は使わない。u1 として申し込まれるはず"
    assert call(mod, "GET /entries/me", "u1")[0] == 200
    status, body = call(mod, "GET /slots")
    assert status == 200 and body.get("remaining") == {"half": 1, "10k": 2}, "残り枠はログインなしで見られる"


@mock_aws
def test_4_取り消すと枠が空く():
    ddb, mod = setup(capacity=1), load()
    call(mod, "POST /entries", "u1", form())
    assert call(mod, "POST /entries", "u2", form())[0] == 409
    status, _ = call(mod, "DELETE /entries/me", "u1")
    assert status == 200 and entered(ddb) == 0, "取り消すと、entered が1減る"
    assert call(mod, "DELETE /entries/me", "u1")[0] == 404, "2回目の取り消しは 404（entered を減らしすぎない）"
    assert entered(ddb) == 0
    assert call(mod, "POST /entries", "u2", form())[0] == 201, "空いた枠に、ほかの人が申し込める"


@mock_aws
def test_5_入力を確かめる():
    ddb, mod = setup(), load()
    for bad, why in [
        (form("full"), "category は half か 10k"),
        (form(name=""), "name は必須"),
        (form(birthday="1990/05/01"), "birthday は YYYY-MM-DD"),
        (form(birthday="2015-01-01"), "大会の日に16歳未満"),
        (form(emergency="abc"), "emergency は電話番号"),
    ]:
        status, _ = call(mod, "POST /entries", "u1", bad)
        assert status == 400, f"{why} → 400 を返そう"
    assert entered(ddb) == 0, "入力が正しくないときは、何も書かない"


def test_6_数えてから書かない():
    src = read("src/entry.py")
    assert "transact_write_items" in src, "申し込みと数え上げは transact_write_items で、1つの取引にしよう"
    assert "attribute_not_exists" in src, "申し込みは attribute_not_exists のときだけ書こう"
    assert re.search(r"entered\s*<\s*(capacity|#\w+)", src), "数え上げは entered < capacity のときだけ増やそう（capacity は予約語）"
    assert not re.search(r"\.scan\(|Select=.COUNT", src), "申し込みのたびに数えない（scan や COUNT は、集中すると遅く、割り込まれる）"
    assert "TransactionConflict" in src, "ほかの取引とぶつかったとき（TransactionConflict）は、少し待ってやり直そう"
    for word in ("birthday", "emergency"):
        assert not re.search(rf"log\.\w+\([^)]*{word}", src), f"ログに {word} を出さない"
