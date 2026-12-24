"""バックアップが、決めたとおりに取れているかを確かめる（CG01-DR-002-H2）。

使い方：
  python backup_audit.py --instance <インスタンス> --receipts <証憑のバケット> \
    --exports <書き出しのバケット> --rpo-minutes 1440
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone

DR_REGION = "asia-northeast2"


def parse_time(text):
    """gcloud の時刻（2027-11-25T01:02:03.456Z や +0000 の形）を datetime にする。"""
    text = text.replace("Z", "+00:00")
    if text[-5] in "+-" and text[-3] != ":":
        text = text[:-2] + ":" + text[-2:]
    return datetime.fromisoformat(text)


def latest(backups, location=None):
    """うまくいった（SUCCESSFUL）バックアップのうち、いちばん新しい終わりの時刻。location を決めたら、その場所のものだけ。"""
    done = [parse_time(b["endTime"]) for b in backups
            if b.get("status") == "SUCCESSFUL" and (location is None or b.get("location") == location)]
    return max(done) if done else None


def audit(backups, config, exports, buckets, now, rpo_minutes):
    """問題を (種類, 説明) のリストで返す。

    backups：gcloud sql backups list の結果
    config：インスタンスの settings.backupConfiguration
    exports：書き出しのバケットのオブジェクト（gcloud storage objects list の結果）
    buckets：{バケットの名前: retention_policy（なければ None）}
    """
    issues = []
    limit = timedelta(minutes=rpo_minutes)
    if not config.get("pointInTimeRecoveryEnabled"):
        issues.append(("NO_PITR", "ポイントインタイムリカバリが無効"))
    if config.get("location") != DR_REGION:
        issues.append(("BACKUP_LOCATION", f"自動バックアップの置き場所が {config.get('location') or '既定（マルチリージョン）'}"))
    last = latest(backups, DR_REGION)
    if last is None:
        issues.append(("NO_BACKUP", "大阪にうまくいったバックアップがない"))
    elif now - last > limit:
        issues.append(("STALE", f"大阪の最新のバックアップが {int((now - last).total_seconds() // 60)} 分前"))
    times = [parse_time(o["creation_time"]) for o in exports]
    if not times:
        issues.append(("NO_EXPORT", "書き出しがない"))
    elif now - max(times) > limit:
        issues.append(("STALE_EXPORT", f"最新の書き出しが {int((now - max(times)).total_seconds() // 60)} 分前"))
    for name, policy in buckets.items():
        if not policy or int(policy.get("retentionPeriod", 0)) <= 0:
            issues.append(("NO_RETENTION", f"{name} に保持ポリシーがない"))
    return issues


def gcloud_json(*args):
    out = subprocess.run(["gcloud", *args, "--format=json"], check=True, capture_output=True, text=True).stdout
    return json.loads(out or "null")


def fetch(instance, receipts, exports_bucket):
    """gcloud で、audit に渡す情報を集める。"""
    backups = gcloud_json("sql", "backups", "list", "--instance", instance)
    config = gcloud_json("sql", "instances", "describe", instance)["settings"]["backupConfiguration"]
    exports = gcloud_json("storage", "objects", "list", f"gs://{exports_bucket}") or []
    buckets = {b: gcloud_json("storage", "buckets", "describe", f"gs://{b}").get("retention_policy")
               for b in (receipts, exports_bucket)}
    return backups, config, exports, buckets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True)
    ap.add_argument("--receipts", required=True)
    ap.add_argument("--exports", required=True)
    ap.add_argument("--rpo-minutes", type=int, default=1440)
    a = ap.parse_args()
    backups, config, exports, buckets = fetch(a.instance, a.receipts, a.exports)
    issues = audit(backups, config, exports, buckets, datetime.now(timezone.utc), a.rpo_minutes)
    print(json.dumps({"backups": len(backups), "exports": len(exports), "issues": issues}, ensure_ascii=False))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
