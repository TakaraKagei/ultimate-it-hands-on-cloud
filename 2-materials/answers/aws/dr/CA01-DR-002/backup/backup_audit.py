"""バックアップが、決めたとおりに取れているかを確かめる（CA01-DR-002-H2）。

使い方：
  python backup_audit.py --db-arn <arn> --tokyo-vault uitho-iroha-tokyo \
    --osaka-vault uitho-iroha-osaka --bucket <証憑のバケット> --rpo-minutes 1440
"""

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone

import boto3


def latest(points):
    """終わった（COMPLETED）復旧ポイントのうち、いちばん新しい作成時刻。なければ None。"""
    done = [p["CreationDate"] for p in points if p.get("Status") == "COMPLETED"]
    return max(done) if done else None


def audit(primary, copies, vault, lock, now, rpo_minutes):
    """問題を (種類, 説明) のリストで返す。

    primary・copies：東京と大阪の復旧ポイントのリスト
    vault：大阪のボールトの情報（describe_backup_vault の結果）
    lock：バケットの Object Lock の設定（get_object_lock_configuration の結果。なければ None）
    """
    issues = []
    limit = timedelta(minutes=rpo_minutes)
    last = latest(primary)
    if last is None:
        issues.append(("NO_BACKUP", "東京に終わったバックアップがない"))
    elif now - last > limit:
        issues.append(("STALE", f"東京の最新のバックアップが {int((now - last).total_seconds() // 60)} 分前"))
    last_copy = latest(copies)
    if last_copy is None:
        issues.append(("NO_COPY", "大阪にコピーがない"))
    elif now - last_copy > limit:
        issues.append(("STALE_COPY", f"大阪の最新のコピーが {int((now - last_copy).total_seconds() // 60)} 分前"))
    if not vault.get("Locked"):
        issues.append(("VAULT_NOT_LOCKED", "大阪のボールトにロックがない"))
    rule = ((lock or {}).get("ObjectLockConfiguration") or {}).get("Rule", {}).get("DefaultRetention")
    if not rule:
        issues.append(("BUCKET_NOT_LOCKED", "証憑のバケットに、既定の保持（Object Lock）がない"))
    return issues


def fetch(db_arn, tokyo_vault, osaka_vault, bucket):
    """AWS から、audit に渡す情報を集める。"""
    tokyo = boto3.client("backup", region_name="ap-northeast-1")
    osaka = boto3.client("backup", region_name="ap-northeast-3")
    s3 = boto3.client("s3", region_name="ap-northeast-1")
    primary = tokyo.list_recovery_points_by_backup_vault(BackupVaultName=tokyo_vault, ByResourceArn=db_arn)["RecoveryPoints"]
    copies = osaka.list_recovery_points_by_backup_vault(BackupVaultName=osaka_vault, ByResourceArn=db_arn)["RecoveryPoints"]
    vault = osaka.describe_backup_vault(BackupVaultName=osaka_vault)
    try:
        lock = s3.get_object_lock_configuration(Bucket=bucket)
    except s3.exceptions.ClientError:
        lock = None
    return primary, copies, vault, lock


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db-arn", required=True)
    ap.add_argument("--tokyo-vault", required=True)
    ap.add_argument("--osaka-vault", required=True)
    ap.add_argument("--bucket", required=True)
    ap.add_argument("--rpo-minutes", type=int, default=1440)
    a = ap.parse_args()
    primary, copies, vault, lock = fetch(a.db_arn, a.tokyo_vault, a.osaka_vault, a.bucket)
    issues = audit(primary, copies, vault, lock, datetime.now(timezone.utc), a.rpo_minutes)
    print(json.dumps({"tokyo_points": len(primary), "osaka_points": len(copies),
                      "osaka_locked": bool(vault.get("Locked")), "issues": issues}, ensure_ascii=False))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
