"""片付けのあとに、このシステムのリソースが残っていないかを確かめる（CG01-CAP-004-H2）。

使い方：python leftovers.py --project <プロジェクトID> --label lesson=16-cap --name uitho-aoba
Cloud Asset Inventory で、ラベルと名前の両方から探す（サービスアカウントやログのシンク、
アラートのポリシーにはラベルが付かないので、名前でも探す）。残っていれば終了コード 1。
"""

import argparse
import json
import subprocess
import sys

# 消せない種類。Cloud KMS のキーリングとキーは消せない（キーのバージョンを破棄済みにする）。別に確かめる
UNDELETABLE = ("cloudkms.googleapis.com/KeyRing", "cloudkms.googleapis.com/CryptoKey",
               "cloudkms.googleapis.com/CryptoKeyVersion")


def gcloud_json(args):
    out = subprocess.run(["gcloud", *args, "--format=json"], check=True, capture_output=True, text=True).stdout
    return json.loads(out or "[]")


def queries(label, name):
    """探す条件の一覧。ラベル・名前・表示名。"""
    key, value = label.split("=", 1)
    return [f"labels.{key}={value}", f"name:{name}", f"displayName:{name}"]


def search(project, query, run=gcloud_json):
    """1つの条件で探し、(種類, 名前) のリストを返す。"""
    found = run(["asset", "search-all-resources", f"--scope=projects/{project}", f"--query={query}"])
    return [(r["assetType"], r["name"]) for r in found]


def short(name):
    """//firestore.googleapis.com/projects/p/databases/x → databases/x（プロジェクトの部分は出さない）。"""
    parts = name.split("/")
    return "/".join(parts[-2:])


def find(project, label, name, run=gcloud_json, ignore=UNDELETABLE):
    """すべての条件で探し、重なりと消せない種類を除いて、種類ごとにまとめる。"""
    seen = set()
    for q in queries(label, name):
        seen.update(search(project, q, run))
    out = {}
    for kind, full in sorted(seen):
        if kind in ignore:
            continue
        out.setdefault(kind, []).append(short(full))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True)
    ap.add_argument("--label", default="lesson=16-cap")
    ap.add_argument("--name", default="uitho-aoba")
    a = ap.parse_args()
    left = find(a.project, a.label, a.name)
    print(json.dumps(left, ensure_ascii=False, indent=1))
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main())
