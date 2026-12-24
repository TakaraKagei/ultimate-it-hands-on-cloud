"""CA01-DR-002-H2 のチェック内容（バックアップが決めたとおりに取れているかを確かめる）。"""

from datetime import datetime, timedelta, timezone

from helpers import TARGET, load

NOW = datetime(2027, 11, 25, 9, 0, tzinfo=timezone.utc)
LOCK = {"ObjectLockConfiguration": {"ObjectLockEnabled": "Enabled",
                                    "Rule": {"DefaultRetention": {"Mode": "GOVERNANCE", "Days": 1}}}}


def mod():
    return load("backup_audit", TARGET / "backup")


def pt(hours_ago, status="COMPLETED"):
    return {"Status": status, "CreationDate": NOW - timedelta(hours=hours_ago)}


def test_1_いちばん新しい復旧ポイント():
    m = mod()
    assert m.latest([pt(30), pt(5), pt(1, "RUNNING")]) == NOW - timedelta(hours=5), "終わった（COMPLETED）ものの中で、いちばん新しいもの"
    assert m.latest([]) is None and m.latest([pt(1, "FAILED")]) is None, "終わったものがなければ None"


def test_2_問題がなければ空():
    m = mod()
    assert m.audit([pt(5)], [pt(4)], {"Locked": True}, LOCK, NOW, 1440) == [], "すべてそろっていれば、問題は0件"


def test_3_古い_ない():
    m = mod()
    kinds = [k for k, _ in m.audit([pt(30)], [], {"Locked": True}, LOCK, NOW, 1440)]
    assert kinds == ["STALE", "NO_COPY"], f"東京が RPO より古い・大阪にない（{kinds}）"
    kinds = [k for k, _ in m.audit([], [pt(26)], {"Locked": True}, LOCK, NOW, 1440)]
    assert kinds == ["NO_BACKUP", "STALE_COPY"], f"東京にない・大阪が古い（{kinds}）"


def test_4_ロック():
    m = mod()
    kinds = [k for k, _ in m.audit([pt(1)], [pt(1)], {"Locked": False}, None, NOW, 1440)]
    assert kinds == ["VAULT_NOT_LOCKED", "BUCKET_NOT_LOCKED"], f"ボールトとバケットのロック（{kinds}）"
    no_rule = {"ObjectLockConfiguration": {"ObjectLockEnabled": "Enabled"}}
    assert [k for k, _ in m.audit([pt(1)], [pt(1)], {"Locked": True}, no_rule, NOW, 1440)] == ["BUCKET_NOT_LOCKED"], \
        "Object Lock が有効でも、既定の保持がなければ守られない"
