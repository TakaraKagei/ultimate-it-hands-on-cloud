"""秘密の値を変える時期の知らせ（Pub/Sub）を受けて、新しい版を作る（CG01-SEC-002）。

Secret Manager は、値を自分では変えない。決めた時期に、SECRET_ROTATE という知らせを Pub/Sub に送るだけ。
本番では Cloud Run functions などで受けるが、教材では手元で pull して動かす。

使い方：python rotator.py サブスクリプション
"""

import json
import secrets
import subprocess
import sys

KEEP_ENABLED = 2  # 新しい版と、1つ前の版だけを有効にしておく（キャッシュしているアプリのため）


def new_value():
    return json.dumps({"api_key": "sk-" + secrets.token_urlsafe(24)})


def plan(event_type, versions, keep=KEEP_ENABLED):
    """何をするかを決める。versions は [(番号, 状態)]。戻り値：(新しい版を作るか, 無効にする番号のリスト)。"""
    if event_type != "SECRET_ROTATE":
        return False, []
    enabled = sorted((int(n) for n, s in versions if s.upper() == "ENABLED"), reverse=True)
    # 新しい版を1つ足すので、いま有効なもののうち keep - 1 個だけを残す
    return True, [str(n) for n in enabled[keep - 1:]]


class Gcloud:
    """gcloud で Secret Manager を操作する。"""

    def __init__(self, secret):
        self.secret = secret

    def run(self, *args, data=None):
        r = subprocess.run(["gcloud", "secrets", *args, "--quiet"], input=data, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(r.stderr)
        return r.stdout

    def versions(self):
        rows = self.run("versions", "list", self.secret, "--format=value(name.basename(),state)")
        return [tuple(line.split("\t")) for line in rows.splitlines() if line]

    def add(self, value):
        return self.run("versions", "add", self.secret, "--data-file=-", "--format=value(name.basename())", data=value).strip()

    def disable(self, n):
        self.run("versions", "disable", n, f"--secret={self.secret}")


def handle(attributes, client):
    """1つの知らせを処理して、したことを返す。"""
    add, disable = plan(attributes.get("eventType"), client.versions())
    done = {"event": attributes.get("eventType"), "added": None, "disabled": []}
    if add:
        done["added"] = client.add(new_value())
    for n in disable:
        client.disable(n)
        done["disabled"].append(n)
    return done


def main(argv=None):
    sub = (argv or sys.argv[1:])[0]
    r = subprocess.run(["gcloud", "pubsub", "subscriptions", "pull", sub, "--auto-ack", "--limit=10", "--format=json"],
                       capture_output=True, text=True)
    for m in json.loads(r.stdout or "[]"):
        attrs = m["message"].get("attributes", {})
        secret = attrs.get("secretId", "").split("/")[-1]
        print(m["message"]["publishTime"], handle(attrs, Gcloud(secret)) if secret else attrs)


if __name__ == "__main__":
    main()
