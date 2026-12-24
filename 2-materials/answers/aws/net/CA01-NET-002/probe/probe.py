"""VPC の中から、どこに届くかを試す（CA01-NET-002）。

Lambda の入口は handler。結果は {試したこと: "OK" / "TIMEOUT" / エラーの種類} の辞書。
"""

import os
import socket
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, ConnectTimeoutError, EndpointConnectionError, ReadTimeoutError

SHORT = Config(connect_timeout=3, read_timeout=3, retries={"total_max_attempts": 1})
UNREACHABLE = (ConnectTimeoutError, EndpointConnectionError, ReadTimeoutError, OSError)
LIMIT_SECONDS = 5  # 1つを試す時間の上限。S3 の名前は8つのアドレスを返すので、全部を待つと長い
POOL = ThreadPoolExecutor(max_workers=8)


def attempt(fn):
    """fn() を試して、結果を短い言葉にする。"""
    try:
        fn()
        return "OK"
    except ClientError as e:
        return e.response["Error"]["Code"]
    except UNREACHABLE:  # つながらない（urllib のタイムアウトも OSError）
        return "TIMEOUT"


def within(fn, seconds=LIMIT_SECONDS):
    """attempt(fn) を、seconds 秒までで打ち切る。"""
    future = POOL.submit(attempt, fn)
    try:
        return future.result(timeout=seconds)
    except FutureTimeout:
        return "TIMEOUT"


def probe(s3, sts, data_bucket, outside_bucket, fetch, seconds=LIMIT_SECONDS):
    """試すことを順に行い、結果の辞書を返す。"""
    return {
        "s3_put_own": within(lambda: s3.put_object(Bucket=data_bucket, Key="probe.txt", Body=b"hi"), seconds),
        "s3_get_own": within(lambda: s3.get_object(Bucket=data_bucket, Key="probe.txt"), seconds),
        "s3_get_outside": within(lambda: s3.get_object(Bucket=outside_bucket, Key="hello.txt"), seconds),
        "sts": within(sts.get_caller_identity, seconds),
        "internet": within(fetch, seconds),
    }


def fetch_internet():
    urllib.request.urlopen("https://checkip.amazonaws.com", timeout=3).read()


def resolve(host):
    """名前が指すアドレス。インターフェース型エンドポイントがあれば、VPC の中のアドレスになる。"""
    try:
        return socket.gethostbyname(host)
    except OSError:
        return "NXDOMAIN"


def handler(event, context):
    region = os.environ.get("AWS_REGION", "ap-northeast-1")
    host = f"sts.{region}.amazonaws.com"
    s3 = boto3.client("s3", region_name=region, config=SHORT)
    sts = boto3.client("sts", region_name=region, endpoint_url=f"https://{host}", config=SHORT)
    result = probe(s3, sts, os.environ["DATA_BUCKET"], os.environ["OUTSIDE_BUCKET"], fetch_internet)
    result["sts_address"] = resolve(host)
    return result
