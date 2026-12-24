"""大阪のコピーから DB を戻し、RTO を測る訓練（CA01-DR-003-H2）。

使い方：
  python drill.py --vault uitho-iroha-osaka --role-arn <AWS Backup のロール> \
    --subnet-group uitho-iroha-dr --security-group <sg> --expected expected.json
  python drill.py --cleanup        # 訓練で作った DB を消す
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import boto3

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "02-backup" / "db"))  # 02 の journaldb.py

REGION = "ap-northeast-3"
TARGET = "uitho-iroha-drill"
DROP = ("DBSnapshotIdentifier", "DBName", "AvailabilityZone")  # 戻すときに渡すと失敗するもの（試して分かった）


def restore_metadata(meta, identifier, subnet_group, security_groups):
    """バックアップの情報から、大阪で戻すための情報を作る。

    InformationalOnly: で始まるもの、aws:backup: で始まるもの、DROP にあるものは、戻すときに渡せない。
    東京のアベイラビリティゾーンは外し、サブネットグループ・セキュリティグループは大阪のものに替える。
    """
    out = {k: v for k, v in meta.items()
           if not k.startswith("InformationalOnly:") and not k.startswith("aws:backup:")}
    for key in DROP:
        out.pop(key, None)
    out["DBInstanceIdentifier"] = identifier
    out["DBSubnetGroupName"] = subnet_group
    out["VpcSecurityGroupIds"] = json.dumps(list(security_groups))
    return out


def compare(expected, actual):
    """戻したデータが、バックアップを取ったときと同じか。違う項目の名前のリストを返す。"""
    return [k for k in ("rows", "sha256_16") if expected.get(k) != actual.get(k)]


def timeline(marks):
    """[(名前, 時刻)] から、始まりからの分を出す。最後が RTO。"""
    start = marks[0][1]
    return [(name, round((t - start).total_seconds() / 60, 1)) for name, t in marks]


def wait(check, interval=20):
    while not check():
        time.sleep(interval)


def run(a):
    backup = boto3.client("backup", region_name=REGION)
    rds = boto3.client("rds", region_name=REGION)
    sm = boto3.client("secretsmanager", region_name=REGION)
    marks = [("start", datetime.now(timezone.utc))]
    point = backup.list_recovery_points_by_backup_vault(BackupVaultName=a.vault)["RecoveryPoints"]
    point = max((p for p in point if p["Status"] == "COMPLETED"), key=lambda p: p["CreationDate"])
    meta = backup.get_recovery_point_restore_metadata(BackupVaultName=a.vault,
                                                      RecoveryPointArn=point["RecoveryPointArn"])["RestoreMetadata"]
    job = backup.start_restore_job(RecoveryPointArn=point["RecoveryPointArn"], IamRoleArn=a.role_arn,
                                   Metadata=restore_metadata(meta, TARGET, a.subnet_group, [a.security_group]),
                                   ResourceType="RDS")["RestoreJobId"]
    wait(lambda: backup.describe_restore_job(RestoreJobId=job)["Status"] in ("COMPLETED", "FAILED", "ABORTED"))
    status = backup.describe_restore_job(RestoreJobId=job)
    if status["Status"] != "COMPLETED":
        raise SystemExit(f"戻せなかった：{status.get('StatusMessage')}")
    marks.append(("restored", datetime.now(timezone.utc)))
    # 東京の Secrets Manager は使えない前提。大阪で、新しいパスワードを Secrets Manager に作らせる
    rds.modify_db_instance(DBInstanceIdentifier=TARGET, ManageMasterUserPassword=True, ApplyImmediately=True)
    wait(lambda: (lambda d: d["DBInstanceStatus"] == "available" and d.get("MasterUserSecret", {}).get("SecretStatus") == "active")(
        rds.describe_db_instances(DBInstanceIdentifier=TARGET)["DBInstances"][0]))
    db = rds.describe_db_instances(DBInstanceIdentifier=TARGET)["DBInstances"][0]
    marks.append(("password_reset", datetime.now(timezone.utc)))
    cred = json.loads(sm.get_secret_value(SecretId=db["MasterUserSecret"]["SecretArn"])["SecretString"])
    import journaldb
    for _ in range(10):  # 新しいパスワードが効くまで、少し待つことがある
        try:
            conn = journaldb.connect(db["Endpoint"]["Address"], cred["username"], cred["password"], a.cafile)
            break
        except Exception:  # noqa: BLE001
            time.sleep(15)
    else:
        raise SystemExit("つなげなかった")
    actual = journaldb.summary(conn)
    marks.append(("verified", datetime.now(timezone.utc)))
    expected = json.loads(Path(a.expected).read_text())
    diff = compare(expected, actual)
    print(json.dumps({"timeline_minutes": timeline(marks), "rto_minutes": timeline(marks)[-1][1],
                      "backup_created": point["CreationDate"].isoformat(), "actual": actual, "diff": diff},
                     ensure_ascii=False))
    return 1 if diff else 0


def cleanup():
    rds = boto3.client("rds", region_name=REGION)
    rds.delete_db_instance(DBInstanceIdentifier=TARGET, SkipFinalSnapshot=True, DeleteAutomatedBackups=True)
    print(f"{TARGET} を消しています（数分かかる）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default="uitho-iroha-osaka")
    ap.add_argument("--role-arn")
    ap.add_argument("--subnet-group", default="uitho-iroha-dr")
    ap.add_argument("--security-group")
    ap.add_argument("--expected", default="expected.json")
    ap.add_argument("--cafile", default="global-bundle.pem")
    ap.add_argument("--cleanup", action="store_true")
    a = ap.parse_args()
    if a.cleanup:
        cleanup()
        return 0
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
