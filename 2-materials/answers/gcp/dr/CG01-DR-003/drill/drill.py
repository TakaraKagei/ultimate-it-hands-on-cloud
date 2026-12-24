"""大阪のバックアップから DB を戻し、RTO を測る訓練（CG01-DR-003-H2）。

使い方：
  export DB_PASSWORD=$(cd ../../02-backup/infra && terraform output -raw db_password)
  python drill.py --source <02 のインスタンス> --my-ip <手元の IP アドレス>
  python drill.py --cleanup        # 訓練で作った DB を消す
"""

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "02-backup" / "db"))  # 02 の journaldb.py
HERE = Path(__file__).resolve().parent


def pick_backup(backups, location):
    """その場所にある、うまくいった（SUCCESSFUL）バックアップのうち、いちばん新しいもの。なければ None。

    backups は gcloud sql backups list --filter=instance:<名前> の結果（name・state・backupInterval を持つ形）。
    """
    ok = [b for b in backups if b.get("state") == "SUCCESSFUL" and b.get("location") == location]
    return max(ok, key=lambda b: b["backupInterval"]["endTime"]) if ok else None


def restore_command(cfg, backup_name, my_ip):
    """新しいインスタンスに戻す gcloud のコマンド（リスト）。

    リージョンなどを変えて新しいインスタンスに戻すには、番号（id）ではなく名前（name）で指定する（試して分かった）。
    """
    return ["gcloud", "sql", "backups", "restore", backup_name,
            f"--restore-instance={cfg['target_instance']}", f"--region={cfg['region']}", f"--tier={cfg['tier']}", f"--edition={cfg['edition']}",
            f"--ssl-mode={cfg['ssl_mode']}", f"--authorized-networks={my_ip}/32", "--quiet"]


def compare(expected, actual):
    """戻したデータが、バックアップを取ったときと同じか。違う項目の名前のリストを返す。"""
    return [k for k in ("rows", "sha256_16") if expected.get(k) != actual.get(k)]


def timeline(marks):
    """[(名前, 時刻)] から、始まりからの分を出す。最後が RTO。"""
    start = marks[0][1]
    return [(name, round((t - start).total_seconds() / 60, 1)) for name, t in marks]


def gcloud_json(*args):
    out = subprocess.run(["gcloud", *args, "--format=json"], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def run(cfg, my_ip):
    marks = [("start", datetime.now(timezone.utc))]
    backup = pick_backup(gcloud_json("sql", "backups", "list", f"--filter=instance:{cfg['source_instance']}"),
                         cfg["backup_location"])
    if backup is None:
        raise SystemExit(f"{cfg['backup_location']} にバックアップがない")
    done = subprocess.run(restore_command(cfg, backup["name"], my_ip), capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit(f"戻せなかった：{done.stderr.strip()[-300:]}")
    marks.append(("restored", datetime.now(timezone.utc)))
    inst = gcloud_json("sql", "instances", "describe", cfg["target_instance"])
    ip = next(a["ipAddress"] for a in inst["ipAddresses"] if a["type"] == "PRIMARY")
    ca = HERE / "drill-ca.pem"
    ca.write_text(inst["serverCaCert"]["cert"])
    import journaldb
    for _ in range(10):
        try:
            conn = journaldb.connect(ip, "iroha", os.environ["DB_PASSWORD"], str(ca), check_hostname=False, strict=False)
            break
        except Exception:  # noqa: BLE001
            time.sleep(15)
    else:
        raise SystemExit("つなげなかった")
    actual = journaldb.summary(conn)
    marks.append(("verified", datetime.now(timezone.utc)))
    expected = json.loads((HERE / cfg["expected"]).read_text())
    diff = compare(expected, actual)
    rto = timeline(marks)[-1][1]
    print(json.dumps({"timeline_minutes": timeline(marks), "rto_minutes": rto,
                      "within_goal": rto <= cfg["rto_goal_minutes"], "backup_end": backup["backupInterval"]["endTime"],
                      "actual": actual, "diff": diff}, ensure_ascii=False))
    return 1 if diff else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(HERE / "drill.yml"))
    ap.add_argument("--source")
    ap.add_argument("--my-ip")
    ap.add_argument("--cleanup", action="store_true")
    a = ap.parse_args()
    cfg = yaml.safe_load(Path(a.config).read_text(encoding="utf-8"))
    if a.source:
        cfg["source_instance"] = a.source
    if a.cleanup:
        subprocess.run(["gcloud", "sql", "instances", "delete", cfg["target_instance"], "--quiet"], check=True)
        return 0
    return run(cfg, a.my_ip)


if __name__ == "__main__":
    sys.exit(main())
