"""CG01-SEC-002 の確かめ：暗号化・公開・署名付きURL・鍵の権限・鍵を無効にしたとき。結果を1行ずつ出す。

使い方：python verify.py（infra で terraform apply したあと）
"""
import json
import subprocess
import time
import urllib.error
import urllib.request

out = json.loads(subprocess.run(["terraform", "-chdir=infra", "output", "-json"], capture_output=True, text=True).stdout)
o = {k: v["value"] for k, v in out.items()}


def g(*args, sa=None, check=False):
    cmd = ["gcloud", *args] + ([f"--impersonate-service-account={sa}"] if sa else []) + ["--quiet"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(r.stderr)
    return r


def result(r):
    if r.returncode == 0:
        return "OK"
    err = [x for x in r.stderr.splitlines() if "ERROR" in x or "denied" in x.lower() or "403" in x]
    return "NG: " + (err[-1] if err else r.stderr.strip().splitlines()[-1])[:150]


def http(url):
    try:
        with urllib.request.urlopen(url, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


res = {}
obj = f"gs://{o['bucket']}/photos/test-{int(time.time())}.txt"
open("/tmp/uitho-photo.txt", "w").write("insurance-card")
res["app_upload"] = result(g("storage", "cp", "/tmp/uitho-photo.txt", obj, sa=o["app_sa"]))
meta = json.loads(g("storage", "objects", "describe", obj, "--format=json", check=True).stdout)
res["object_kms_key_is_ours"] = (meta.get("kms_key") or meta.get("kmsKeyName", "")).startswith(o["key"])
url = g("storage", "sign-url", obj, "--region=asia-northeast1", "--duration=5m", "--format=value(signed_url)", sa=o["app_sa"]).stdout.strip()
res["signed_url_get"] = http(url)
short = g("storage", "sign-url", obj, "--region=asia-northeast1", "--duration=2s", "--format=value(signed_url)", sa=o["app_sa"]).stdout.strip()
time.sleep(5)
res["expired_signed_url_get"] = http(short)
res["anonymous_get"] = http(f"https://storage.googleapis.com/{obj[5:]}")
res["make_public"] = result(g("storage", "buckets", "add-iam-policy-binding", f"gs://{o['bucket']}",
                              "--member=allUsers", "--role=roles/storage.objectViewer"))
res["viewer_get"] = result(g("storage", "cat", obj, sa=o["viewer_sa"]))
res["me_get"] = result(g("storage", "cat", obj))
res["viewer_secret"] = result(g("secrets", "versions", "access", "latest", f"--secret={o['secret']}", sa=o["viewer_sa"]))
res["app_secret"] = result(g("secrets", "versions", "access", "latest", f"--secret={o['secret']}", sa=o["app_sa"]))
key_name, ring = o["key"].split("/")[-1], o["key"].split("/")[-3]
kargs = [f"--keyring={ring}", "--location=asia-northeast1"]
res["key_admin_describe"] = result(g("kms", "keys", "describe", key_name, *kargs, sa=o["key_admin_sa"]))
res["key_admin_encrypt"] = result(g("kms", "encrypt", f"--key={key_name}", *kargs, "--plaintext-file=/tmp/uitho-photo.txt",
                                    "--ciphertext-file=/tmp/uitho-photo.enc", sa=o["key_admin_sa"]))
res["me_encrypt"] = result(g("kms", "encrypt", f"--key={key_name}", *kargs, "--plaintext-file=/tmp/uitho-photo.txt",
                             "--ciphertext-file=/tmp/uitho-photo.enc"))
for k, v in res.items():
    print(f"{k}: {v}", flush=True)

# 鍵の版を無効にすると、だれも読めなくなる（クリプトシュレッディングの考え方）
ver = json.loads(g("kms", "keys", "describe", key_name, *kargs, "--format=json", check=True).stdout)["primary"]["name"].split("/")[-1]
t = time.time()
g("kms", "keys", "versions", "disable", ver, f"--key={key_name}", *kargs, check=True)
for _ in range(60):
    r = g("storage", "cat", obj, sa=o["app_sa"])
    if r.returncode:
        print("after_disable_app_get:", result(r), f"({round(time.time() - t)}s)", flush=True)
        break
    time.sleep(10)
g("kms", "keys", "versions", "enable", ver, f"--key={key_name}", *kargs, check=True)
t = time.time()
for _ in range(60):
    if g("storage", "cat", obj, sa=o["app_sa"]).returncode == 0:
        print("after_enable_app_get: OK", f"({round(time.time() - t)}s)", flush=True)
        break
    time.sleep(10)
