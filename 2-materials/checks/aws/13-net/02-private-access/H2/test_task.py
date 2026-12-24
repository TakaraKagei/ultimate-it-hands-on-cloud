"""CA01-NET-002-H2 のチェック内容（VPC の中から、どこに届くかを試す）。"""

import time

from botocore.exceptions import ClientError, ConnectTimeoutError

from helpers import TARGET, load


def denied(*a, **k):
    raise ClientError({"Error": {"Code": "AccessDenied", "Message": "x"}}, "GetObject")


def unreachable(*a, **k):
    raise ConnectTimeoutError(endpoint_url="https://s3.ap-northeast-1.amazonaws.com")


class FakeS3:
    def __init__(self, own, outside):
        self.own, self.outside = own, outside

    def put_object(self, Bucket, **k):
        return self.own()

    def get_object(self, Bucket, **k):
        return self.own() if Bucket == "data" else self.outside()


class FakeSTS:
    def __init__(self, fn):
        self.get_caller_identity = fn


def ok(*a, **k):
    return {}


def test_1_結果を短い言葉に():
    p = load("probe", TARGET / "probe")
    assert p.attempt(ok) == "OK"
    assert p.attempt(denied) == "AccessDenied", "ClientError は、エラーの種類（Code）を返す"
    assert p.attempt(unreachable) == "TIMEOUT", "つながらないときは TIMEOUT"

    def oserror():
        raise OSError("timed out")
    assert p.attempt(oserror) == "TIMEOUT", "urllib のタイムアウト（OSError）も TIMEOUT"


def test_2_時間で打ち切る():
    p = load("probe", TARGET / "probe")
    start = time.time()
    assert p.within(lambda: time.sleep(3), 0.5) == "TIMEOUT", "上限の時間を過ぎたら TIMEOUT"
    assert time.time() - start < 2, "上限の時間で、待つのをやめよう"


def test_3_エンドポイントがあるとき():
    p = load("probe", TARGET / "probe")
    r = p.probe(FakeS3(ok, denied), FakeSTS(ok), "data", "outside", unreachable)
    assert r == {"s3_put_own": "OK", "s3_get_own": "OK", "s3_get_outside": "AccessDenied",
                 "sts": "OK", "internet": "TIMEOUT"}, f"結果：{r}"


def test_4_出口もエンドポイントもないとき():
    p = load("probe", TARGET / "probe")
    r = p.probe(FakeS3(unreachable, unreachable), FakeSTS(unreachable), "data", "outside", unreachable)
    assert set(r.values()) == {"TIMEOUT"}, f"すべて TIMEOUT になるはず：{r}"
