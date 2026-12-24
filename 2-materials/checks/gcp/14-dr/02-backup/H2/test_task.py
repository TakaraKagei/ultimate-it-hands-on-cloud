"""CG01-DR-002-H2 のチェック内容（バックアップが決めたとおりに取れているかを確かめる）。"""

from datetime import datetime, timezone

from helpers import TARGET, load

NOW = datetime(2027, 11, 25, 9, 0, tzinfo=timezone.utc)
CONFIG = {"pointInTimeRecoveryEnabled": True, "location": "asia-northeast2"}
POLICY = {"retentionPeriod": "86400"}


def mod():
    return load("backup_audit", TARGET / "backup")


def bk(end, status="SUCCESSFUL", location="asia-northeast2"):
    return {"status": status, "location": location, "endTime": end}


def test_1_時刻と最新():
    m = mod()
    assert m.parse_time("2027-11-25T01:02:03.456Z") == datetime(2027, 11, 25, 1, 2, 3, 456000, tzinfo=timezone.utc)
    assert m.parse_time("2027-11-25T01:02:03+0000") == datetime(2027, 11, 25, 1, 2, 3, tzinfo=timezone.utc), "+0000 の形も読む"
    bs = [bk("2027-11-24T18:30:00Z"), bk("2027-11-25T08:00:00Z", "FAILED"), bk("2027-11-25T07:00:00Z", location="asia")]
    assert m.latest(bs, "asia-northeast2") == datetime(2027, 11, 24, 18, 30, tzinfo=timezone.utc), "大阪の、うまくいったものだけ"
    assert m.latest([], None) is None


def test_2_問題がなければ空():
    m = mod()
    out = m.audit([bk("2027-11-24T18:30:00Z")], CONFIG, [{"creation_time": "2027-11-24T19:00:00+0000"}],
                  {"receipts": POLICY, "exports": POLICY}, NOW, 1440)
    assert out == [], f"すべてそろっていれば、問題は0件（{out}）"


def test_3_設定の問題():
    m = mod()
    out = m.audit([bk("2027-11-24T18:30:00Z", location="asia")], {"pointInTimeRecoveryEnabled": False}, [],
                  {"receipts": None, "exports": POLICY}, NOW, 1440)
    kinds = [k for k, _ in out]
    assert kinds == ["NO_PITR", "BACKUP_LOCATION", "NO_BACKUP", "NO_EXPORT", "NO_RETENTION"], f"見つかった問題：{kinds}"


def test_4_古い():
    m = mod()
    out = m.audit([bk("2027-11-23T18:30:00Z")], CONFIG, [{"creation_time": "2027-11-23T19:00:00+0000"}],
                  {"receipts": POLICY}, NOW, 1440)
    assert [k for k, _ in out] == ["STALE", "STALE_EXPORT"], "RPO より古いバックアップと書き出し"
