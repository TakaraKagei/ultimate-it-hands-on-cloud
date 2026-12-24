# 知らせる先（メールなど）は、運用する人が自分で足す。ここでは notification_channels を空にしておく
locals {
  run_filter = "resource.type = \"cloud_run_revision\" AND resource.labels.service_name = \"${var.name}\""
}

# サーバーの誤り（5xx）が、5分で5回以上
resource "google_monitoring_alert_policy" "errors_5xx" {
  display_name = "${var.name} 5xx"
  combiner     = "OR"
  conditions {
    display_name = "5xx が5分で5回以上"
    condition_threshold {
      filter          = "${local.run_filter} AND metric.type = \"run.googleapis.com/request_count\" AND metric.labels.response_code_class = \"5xx\""
      comparison      = "COMPARISON_GT"
      threshold_value = 4
      duration        = "0s"
      aggregations {
        alignment_period     = "300s"
        per_series_aligner   = "ALIGN_SUM"
        cross_series_reducer = "REDUCE_SUM"
      }
      trigger {
        count = 1
      }
    }
  }
  depends_on = [google_project_service.api]
}

# 95% の応答が1秒を超えた状態が15分続いた
resource "google_monitoring_alert_policy" "latency_p95" {
  display_name = "${var.name} p95"
  combiner     = "OR"
  conditions {
    display_name = "p95 が1秒を超えた"
    condition_threshold {
      filter          = "${local.run_filter} AND metric.type = \"run.googleapis.com/request_latencies\""
      comparison      = "COMPARISON_GT"
      threshold_value = 1000
      duration        = "900s"
      aggregations {
        alignment_period     = "300s"
        per_series_aligner   = "ALIGN_PERCENTILE_95"
        cross_series_reducer = "REDUCE_MAX"
      }
      trigger {
        count = 1
      }
    }
  }
  depends_on = [google_project_service.api]
}

# 外から5分ごとに、空きの確認が返ってくるかを見る
resource "google_monitoring_uptime_check_config" "slots" {
  display_name = "${var.name} slots"
  timeout      = "10s"
  period       = "300s"
  http_check {
    path         = "/slots?date=2028-04-03"
    port         = 443
    use_ssl      = true
    validate_ssl = true
  }
  monitored_resource {
    type = "uptime_url"
    labels = {
      project_id = var.project_id
      host       = trimprefix(google_cloudfunctions2_function.app.service_config[0].uri, "https://")
    }
  }
}

resource "google_monitoring_alert_policy" "uptime" {
  display_name = "${var.name} uptime"
  combiner     = "OR"
  conditions {
    display_name = "外から確かめて失敗"
    condition_threshold {
      filter          = "resource.type = \"uptime_url\" AND metric.type = \"monitoring.googleapis.com/uptime_check/check_passed\" AND metric.labels.check_id = \"${google_monitoring_uptime_check_config.slots.uptime_check_id}\""
      comparison      = "COMPARISON_GT"
      threshold_value = 1
      duration        = "600s"
      aggregations {
        alignment_period     = "300s"
        per_series_aligner   = "ALIGN_NEXT_OLDER"
        cross_series_reducer = "REDUCE_COUNT_FALSE"
        group_by_fields      = ["resource.label.*"]
      }
      trigger {
        count = 1
      }
    }
  }
}
