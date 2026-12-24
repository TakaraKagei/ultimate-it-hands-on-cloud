"""秘密の値を今すぐ変え、かかった時間と、アプリが止まらないことを確かめる。"""
import json, subprocess, time, boto3
o = {k: v["value"] for k, v in json.loads(subprocess.run(["terraform", "-chdir=infra", "output", "-json"], capture_output=True, text=True).stdout).items()}
sm = boto3.client("secretsmanager"); lam = boto3.client("lambda")
def call(p): return json.loads(lam.invoke(FunctionName=o["app_function"], Payload=json.dumps(p).encode())["Payload"].read())
def current():
    d = sm.describe_secret(SecretId=o["secret_arn"])["VersionIdsToStages"]
    return next(v for v, s in d.items() if "AWSCURRENT" in s)
a = call({"action": "sms_key"}); before = current()
print("app_before", a["version"] == before, a["cached"], a["looks_valid"], flush=True)
t = time.time(); sm.rotate_secret(SecretId=o["secret_arn"])
for _ in range(120):
    if current() != before: break
    time.sleep(1)
print("rotated_secs", round(time.time() - t, 1), flush=True)
b = call({"action": "sms_key"})
print("app_after", "uses_old_cached" if b["version"] == before else "uses_new", b["cached"], flush=True)
prev = sm.get_secret_value(SecretId=o["secret_arn"], VersionStage="AWSPREVIOUS")["VersionId"]
print("previous_is_old_version", prev == before, flush=True)
