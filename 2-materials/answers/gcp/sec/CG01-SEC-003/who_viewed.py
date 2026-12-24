"""データアクセスの監査ログから、だれが、どの写真を、いつ見たかを出す（CG01-SEC-003）。

使い方：python who_viewed.py ログバケット 写真のバケット [さかのぼる時間（既定 24）]
"""

import json
import subprocess
import sys

READ_METHODS = {"storage.objects.get"}


def who(auth):
    """authenticationInfo から、人が読める名前を作る。名前がなければ、だれか分からないアクセス。"""
    email = (auth or {}).get("principalEmail")
    if not email:
        return "anonymous"
    kind = "sa" if email.endswith(".gserviceaccount.com") else "user"
    return f"{kind}:{email.split('@')[0]}"


def views(entries, bucket):
    """ログのエントリから、写真を読んだ（読もうとした）ものだけを、時刻の順に取り出す。"""
    out = []
    for e in entries:
        p = e.get("protoPayload", {})
        res = p.get("resourceName", "")
        if p.get("methodName") not in READ_METHODS or f"/buckets/{bucket}/objects/" not in res:
            continue
        code = p.get("status", {}).get("code", 0)
        out.append({"time": e["timestamp"], "who": who(p.get("authenticationInfo")), "object": res.split("/objects/", 1)[1],
                    "ok": code == 0, "code": code})
    return sorted(out, key=lambda v: v["time"])


def summary(vs):
    s = {}
    for v in vs:
        x = s.setdefault(v["who"], {"objects": set(), "ok": 0, "denied": 0})
        x["objects"].add(v["object"])
        x["ok" if v["ok"] else "denied"] += 1
    return {k: {"photos": len(v["objects"]), "ok": v["ok"], "denied": v["denied"]} for k, v in s.items()}


def load(log_bucket, bucket, hours):
    f = f'logName:"cloudaudit.googleapis.com%2Fdata_access" AND protoPayload.methodName="storage.objects.get" AND resource.labels.bucket_name="{bucket}"'
    r = subprocess.run(["gcloud", "logging", "read", f, f"--bucket={log_bucket}", "--location=asia-northeast1",
                        "--view=_AllLogs", f"--freshness={hours}h", "--limit=1000", "--format=json"],
                       capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)
    return json.loads(r.stdout or "[]")


def main(argv=None):
    argv = argv or sys.argv[1:]
    vs = views(load(argv[0], argv[1], int(argv[2]) if len(argv) > 2 else 24), argv[1])
    for v in vs:
        print(f"{v['time'][:19]}  {'OK' if v['ok'] else 'DENIED':<7}{v['who']:<28}{v['object']}")
    for k, v in summary(vs).items():
        print(f"{k}: 写真 {v['photos']} 枚、見た {v['ok']} 回、断られた {v['denied']} 回")


if __name__ == "__main__":
    main()
