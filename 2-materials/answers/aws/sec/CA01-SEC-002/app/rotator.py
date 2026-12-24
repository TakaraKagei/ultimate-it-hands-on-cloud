"""SMS の API キーを変える、Secrets Manager のローテーションの関数（CA01-SEC-002）。

Secrets Manager は、次の4つの段階で、この関数を順に呼ぶ（event["Step"]）。
  createSecret：新しい値を作り、AWSPENDING として置く
  setSecret   ：送り先のサービスに、新しい値を登録する（ここでは、登録したことにする）
  testSecret  ：新しい値で使えるかを確かめる
  finishSecret：AWSCURRENT を新しい値に移す。前の値は AWSPREVIOUS として残る
"""

import json
import secrets

import boto3

sm = boto3.client("secretsmanager")


def handler(event, context):
    arn, token, step = event["SecretId"], event["ClientRequestToken"], event["Step"]
    meta = sm.describe_secret(SecretId=arn)
    stages = meta["VersionIdsToStages"].get(token, [])
    if "AWSCURRENT" in stages:
        return  # すでに切り替わっている（もう一度呼ばれても、何もしない）
    if step == "createSecret":
        try:
            sm.get_secret_value(SecretId=arn, VersionId=token, VersionStage="AWSPENDING")
        except sm.exceptions.ResourceNotFoundException:
            new = {"api_key": "sk-" + secrets.token_urlsafe(24)}
            sm.put_secret_value(SecretId=arn, ClientRequestToken=token, SecretString=json.dumps(new),
                                VersionStages=["AWSPENDING"])
    elif step == "setSecret":
        print("送り先のサービスに、新しいキーを登録した（教材では登録したことにする）")
    elif step == "testSecret":
        v = json.loads(sm.get_secret_value(SecretId=arn, VersionId=token, VersionStage="AWSPENDING")["SecretString"])
        if not v["api_key"].startswith("sk-"):
            raise ValueError("新しいキーの形がおかしい")
    elif step == "finishSecret":
        current = next(v for v, s in meta["VersionIdsToStages"].items() if "AWSCURRENT" in s)
        sm.update_secret_version_stage(SecretId=arn, VersionStage="AWSCURRENT", MoveToVersionId=token,
                                       RemoveFromVersionId=current)
        print(f"AWSCURRENT を新しい版に移した（前の版は AWSPREVIOUS）")
    else:
        raise ValueError(f"知らない段階：{step}")
