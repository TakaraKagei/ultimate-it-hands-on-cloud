"""02 の確かめ：暗号化・公開・TLS・鍵の権限・秘密の値のローテーション。結果を1行ずつ出す。"""
import json, subprocess, sys, time, urllib.request, urllib.error
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

R = "ap-northeast-1"
out = json.loads(subprocess.run(["terraform", "-chdir=infra", "output", "-json"], capture_output=True, text=True).stdout)
o = {k: v["value"] for k, v in out.items()}
lam = boto3.client("lambda", region_name=R)

def call(payload):
    r = lam.invoke(FunctionName=o["app_function"], Payload=json.dumps(payload).encode())
    return json.loads(r["Payload"].read())

def http(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code

def err(f):
    try:
        f(); return "OK"
    except ClientError as e:
        return e.response["Error"]["Code"] + ": " + e.response["Error"]["Message"][:110]

def assume(arn):
    c = boto3.client("sts").assume_role(RoleArn=arn, RoleSessionName="uitho-check")["Credentials"]
    return boto3.Session(aws_access_key_id=c["AccessKeyId"], aws_secret_access_key=c["SecretAccessKey"],
                         aws_session_token=c["SessionToken"], region_name=R)

res = {}
rid = call({"action": "reserve", "name": "テスト 太郎", "symptom": "3日前から熱がある"})["id"]
key = call({"action": "upload_photo", "id": rid, "body": "insurance-card"})["key"]
res["presigned_get"] = http(call({"action": "photo_url", "key": key})["url"])
res["anonymous_get"] = http(f"https://{o['bucket']}.s3.{R}.amazonaws.com/{key}")
short = call({"action": "photo_url", "key": key, "expires": 3})["url"]
time.sleep(6)
res["expired_presigned_get"] = http(short)
s3 = boto3.client("s3", region_name=R)
h = s3.head_object(Bucket=o["bucket"], Key=key)
res["object_encryption"] = [h.get("ServerSideEncryption"), h.get("SSEKMSKeyId") == o["key_arn"], h.get("BucketKeyEnabled")]
t = boto3.client("dynamodb", region_name=R).describe_table(TableName=o["table"])["Table"]["SSEDescription"]
res["table_encryption"] = [t.get("SSEType"), t.get("KMSMasterKeyArn") == o["key_arn"]]
plain = boto3.client("s3", region_name=R, use_ssl=False, endpoint_url=f"http://s3.{R}.amazonaws.com")
res["put_without_tls"] = err(lambda: plain.put_object(Bucket=o["bucket"], Key="photos/x.txt", Body=b"x"))
res["list_without_tls"] = err(lambda: plain.list_objects_v2(Bucket=o["bucket"]))
res["put_with_other_key"] = err(lambda: s3.put_object(Bucket=o["bucket"], Key="photos/y.txt", Body=b"y",
                                                      ServerSideEncryption="aws:kms", SSEKMSKeyId="alias/aws/s3"))
res["me_admin_get"] = err(lambda: s3.get_object(Bucket=o["bucket"], Key=key))
nk = assume(o["no_key_reader_role"]).client("s3")
res["no_key_reader_list"] = err(lambda: nk.list_objects_v2(Bucket=o["bucket"]))
res["no_key_reader_get"] = err(lambda: nk.get_object(Bucket=o["bucket"], Key=key))
ka = assume(o["key_admin_role"]).client("kms")
res["key_admin_describe"] = err(lambda: ka.describe_key(KeyId=o["key_arn"]))
res["key_admin_encrypt"] = err(lambda: ka.encrypt(KeyId=o["key_arn"], Plaintext=b"x"))
res["key_rotation"] = boto3.client("kms", region_name=R).get_key_rotation_status(KeyId=o["key_arn"])
res["key_rotation"].pop("ResponseMetadata", None)
for k, v in res.items():
    print(f"{k}: {v}")
