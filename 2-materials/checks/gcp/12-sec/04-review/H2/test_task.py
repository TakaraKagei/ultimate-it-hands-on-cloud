"""CG01-SEC-004-H2 のチェック内容（委託先の Terraform を直し、plan で確かめる）。"""

import json

from helpers import load, read


def after():
    return json.loads(read("after/plan-after.json"))


def test_1_危ない設定がない():
    found = load("review_plan").review(after())
    high = [f"{f['address']} {f['rule']}" for f in found if f["severity"] == "high"]
    assert not high, f"直した plan に、まだ high がある：{high}"


def test_2_必要なものは残っている():
    addrs = {r["address"] for r in after()["planned_values"]["root_module"]["resources"]}
    for a in ("google_storage_bucket.photos", "google_sql_database_instance.reservations", "google_sql_user.app", "google_service_account.app"):
        assert a in addrs, f"{a} を消して直すのではなく、設定を直そう"
    assert "google_service_account_key.app" not in addrs, "サービスアカウントのキーは作らない"


def test_3_直し方():
    tf = read("after/main.tf")
    assert "CLOUD_IAM_SERVICE_ACCOUNT" in tf, "データベースには、パスワードではなく IAM のデータベース認証で"
    assert "Aoba2024" not in tf and "allUsers" not in tf
    assert 'ssl_mode        = "ENCRYPTED_ONLY"' in tf or 'ssl_mode = "ENCRYPTED_ONLY"' in tf, "データベースへの通信は TLS を必須に"
    assert "roles/editor" not in tf, "アプリには、使う権限だけを"
