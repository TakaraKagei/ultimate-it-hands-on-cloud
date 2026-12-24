"""CG01-OPS-002-H1 のチェック内容（Cloud Monitoring で SLO を見張る）。"""

import re

from helpers import read


def test_1_入口で数える():
    m = read("infra/monitoring.tf")
    assert m.count("google_logging_metric") >= 2, "注文の件数と失敗を、ログから数えるメトリクスにしよう"
    assert "run.googleapis.com%2Frequests" in m, "Cloud Run が入口で残すリクエストのログで数える（アプリのログではなく）"
    assert re.search(r"status\s*>=\s*500", m), "失敗は 5xx"
    assert "/checkout" in m, "注文（POST /checkout）だけを数える"


def test_2_SLOと燃え方():
    m = read("infra/monitoring.tf")
    assert "google_monitoring_slo" in m and "good_total_ratio" in m, "SLO を作り、件数の割合で測る"
    assert "select_slo_burn_rate" in m, "燃え方は select_slo_burn_rate で見る"
    assert '3600s' in m and '300s' in m, "窓は 1時間と 5分"
    assert re.search(r'combiner\s*=\s*"AND"', m), "両方の窓がそろったときだけ起こす"


def test_3_待ち時間と稼働時間():
    m = read("infra/monitoring.tf")
    assert "REDUCE_PERCENTILE_95" in m, "待ち時間は p95 で見よう"
    assert "google_monitoring_uptime_check_config" in m, "外から定期的に呼んで、届くかを確かめる"
    assert not re.search(r'path\s*=\s*"/healthz"', m), "Cloud Run では /healthz はアプリに届かない（z で終わるパスは予約）"
    assert "google_monitoring_dashboard" in m, "最初に見る画面"


def test_4_通知():
    n = read("infra/notify.tf")
    assert "google_pubsub_topic" in n and "google_monitoring_notification_channel" in n, "通知の行き先"
    assert "roles/pubsub.publisher" in n, "Cloud Monitoring の通知用のサービスアカウントに、送る権限を"
    assert "depends_on" in n, "サービスアカウントは、最初の Pub/Sub の通知チャネルを作ったときにできる"
