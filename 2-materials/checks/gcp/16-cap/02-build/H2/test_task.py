"""CG01-CAP-002-H2 のチェック内容（関数・Firestore・ログ・監視を Terraform で書く）。"""

from helpers import TARGET, Terraform, block


def tf():
    return Terraform(TARGET / "infra")


def test_1_データベース():
    t = tf()
    db = t.resource("google_firestore_database")
    assert db.get("type") == "FIRESTORE_NATIVE", "ネイティブモード"
    assert db.get("point_in_time_recovery_enablement") == "POINT_IN_TIME_RECOVERY_ENABLED", "PITR で前の日の状態まで戻せるように"
    labels = str([p.get("default_labels") for p in t.providers("google")])
    assert "project" in labels and "system" in labels, "default_labels で project・system を付ける"


def test_2_関数():
    t = tf()
    fn = t.resource("google_cloudfunctions2_function")
    sc = block(fn, "service_config")
    assert sc.get("max_instance_request_concurrency", 1) > 1, "1台で同時に受ける数を決める（既定は1）"
    assert sc.get("max_instance_count"), "最大の台数を決める（いたずらで費用が増えないように）"
    assert "google_service_account" in str(sc.get("service_account_email")), "関数専用のサービスアカウント"
    iam = t.resource("google_project_iam_member")
    assert iam.get("role") == "roles/datastore.user" and block(iam, "condition"), "このデータベースだけに絞る（condition）"
    inv = t.resource("google_cloud_run_service_iam_member")
    assert inv.get("member") == "allUsers" and inv.get("role") == "roles/run.invoker", "市民の画面から呼べるように"


def test_3_記録は1年():
    t = tf()
    b = t.resource("google_logging_project_bucket_config")
    r = b.get("retention_days")
    var = t.variables().get("log_retention_days")
    var = var[0] if isinstance(var, list) else (var or {})
    assert r == 365 or ("log_retention_days" in str(r) and var.get("default") == 365), "ログのバケットの保存は365日"
    sink = t.resource("google_logging_project_sink")
    assert "cloud_run_revision" in str(sink.get("filter")), "このシステムのログだけを、そのバケットへ送る"


def test_4_監視():
    t = tf()
    pols = t.resources("google_monitoring_alert_policy")
    text = str(pols)
    assert "5xx" in text and "request_latencies" in text, "5xx と遅さのアラートのポリシー"
    assert "ALIGN_PERCENTILE_95" in text and "1000" in text, "p95 が1秒（1000ms）を超えたら"
    up = t.resource("google_monitoring_uptime_check_config")
    assert "service_config" in str(up) or "uri" in str(up), "外からの確認は、run.app の URL で（cloudfunctions.net は後ろに名前が付く）"
