"""Cloud Asset Inventory のフィードが Pub/Sub に送ったものを、決めた秒数だけ読んで短く出す。

使い方：python read_findings.py サブスクリプションの名前 [秒数（既定 60）]
gcloud pubsub subscriptions pull を使う。読んだものは受け取り済み（ack）にする。
"""

import base64
import json
import re
import subprocess
import sys
import time


def pull(subscription):
    out = subprocess.run(
        ["gcloud", "pubsub", "subscriptions", "pull", subscription, "--auto-ack", "--limit=10", "--format=json"],
        capture_output=True, text=True, check=True).stdout
    return json.loads(out or "[]")


def line(message):
    data = base64.b64decode(message.get("data", "")).decode("utf-8", "replace")
    try:
        body = json.loads(data)
    except json.JSONDecodeError:
        feed = re.search(r"real time feed (\S+?),", data)
        return f"（はじめのあいさつ）{feed.group(1) if feed else data[:60]}"
    asset = body.get("asset", {})
    name = asset.get("name", "").rsplit("/", 1)[-1]
    return f"{asset.get('assetType')}  {name}  前の状態={body.get('priorAssetState')}"


def main():
    subscription = sys.argv[1]
    seconds = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    start = time.time()
    count = 0
    while time.time() - start < seconds:
        for r in pull(subscription):
            print(f"+{int(time.time() - start):>3}秒  {line(r['message'])}", flush=True)
            count += 1
        time.sleep(5)
    print(f"{count} 件")


if __name__ == "__main__":
    main()
