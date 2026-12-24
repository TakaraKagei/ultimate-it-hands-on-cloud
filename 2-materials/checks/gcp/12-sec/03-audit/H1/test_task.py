"""CG01-SEC-003-H1 のチェック内容（データアクセスの監査ログを残し、危ない操作をすぐ知る）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_データアクセスの監査ログ():
    a = flat(read("infra/audit.tf"))
    assert "google_project_iam_audit_config" in a, "データアクセスの監査ログは、既定では記録されない"
    for s in ("storage.googleapis.com", "cloudkms.googleapis.com", "secretmanager.googleapis.com"):
        assert s in a, f"{s} の読み取りを記録しよう"
    assert '"DATA_READ"' in a, "読んだ記録（DATA_READ）"


def test_2_記録の置き場所():
    a = flat(read("infra/audit.tf"))
    assert "google_logging_project_bucket_config" in a and re.search(r"retention_days = (var\.\w+|\d+)", a), \
        "記録を、決めた日数だけ残すログバケット"
    assert "google_logging_project_sink" in a and "cloudaudit.googleapis.com" in a, "監査ログを、そのバケットに送るシンク"


def test_3_すぐ知らせる():
    d = read("infra/detect.tf")
    assert "condition_matched_log" in d, "ログに基づくアラート"
    for m in ("DestroyCryptoKeyVersion", "UpdateCryptoKeyVersion", "storage.setIamPermissions"):
        assert m in d, f"{m} を知らせよう"
    assert "notification_rate_limit" in d, "ログに基づくアラートには、通知の間隔（notification_rate_limit）が要る"
    assert "var.photos_bucket" in d and "var.key" in d, "このシステムのバケットと鍵に絞ろう"
    assert "principalEmail" in d, "だれがしたかを、通知に入れよう（label_extractors）"
