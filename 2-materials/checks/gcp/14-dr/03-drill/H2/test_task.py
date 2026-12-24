"""CG01-DR-003-H2 のチェック内容（大阪のバックアップを選んで戻し、データと RTO を確かめる）。"""

from datetime import datetime, timedelta, timezone

from helpers import TARGET, load

CFG = {"source_instance": "uitho-iroha-journal-abc123", "target_instance": "uitho-iroha-drill-01",
       "region": "asia-northeast2", "tier": "db-f1-micro", "edition": "ENTERPRISE", "ssl_mode": "ENCRYPTED_ONLY"}


def mod():
    return load("drill", TARGET / "drill")


def test_1_バックアップを選ぶ():
    def b(name, state, location, end):
        return {"name": f"projects/p/backups/{name}", "state": state, "location": location,
                "backupInterval": {"startTime": end, "endTime": end}}
    bs = [b("1", "SUCCESSFUL", "asia-northeast2", "2027-11-24T18:30:00Z"),
          b("2", "SUCCESSFUL", "asia", "2027-11-25T08:00:00Z"),
          b("3", "FAILED", "asia-northeast2", "2027-11-25T09:00:00Z"),
          b("4", "SUCCESSFUL", "asia-northeast2", "2027-11-25T03:00:00Z")]
    assert mod().pick_backup(bs, "asia-northeast2")["name"].endswith("/4"), "大阪の、うまくいったものの中で、いちばん新しいもの"
    assert mod().pick_backup(bs[1:3], "asia-northeast2") is None


def test_2_戻すコマンド():
    cmd = mod().restore_command(CFG, "projects/p/backups/42", "203.0.113.10")
    assert cmd[:5] == ["gcloud", "sql", "backups", "restore", "projects/p/backups/42"], "新しいインスタンスへは、バックアップの名前（name）で戻す"
    for flag in ("--restore-instance=uitho-iroha-drill-01",
                 "--region=asia-northeast2", "--ssl-mode=ENCRYPTED_ONLY", "--authorized-networks=203.0.113.10/32"):
        assert flag in cmd, f"{flag} がない"


def test_3_データを比べる():
    m = mod()
    exp = {"rows": 2000, "sha256_16": "abc"}
    assert m.compare(exp, {"rows": 2000, "sha256_16": "abc", "last_created_at": "y"}) == []
    assert m.compare(exp, {"rows": 1999, "sha256_16": "def"}) == ["rows", "sha256_16"]


def test_4_RTOを測る():
    t0 = datetime(2027, 11, 20, 1, 0, tzinfo=timezone.utc)
    marks = [("start", t0), ("restored", t0 + timedelta(minutes=12)), ("verified", t0 + timedelta(minutes=21, seconds=30))]
    assert mod().timeline(marks) == [("start", 0.0), ("restored", 12.0), ("verified", 21.5)]
