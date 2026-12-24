# 通知先：Pub/Sub のトピック。アラートの中身（JSON）を、あとで読める
# メールで受け取るときは、google_monitoring_notification_channel の type を "email" にする
data "google_project" "this" {}

resource "google_pubsub_topic" "alerts" {
  name = "uitho-kodama-alerts"
}

resource "google_pubsub_subscription" "alerts" {
  name                       = "uitho-kodama-alerts-read"
  topic                      = google_pubsub_topic.alerts.id
  message_retention_duration = "86400s"
}

# Cloud Monitoring の通知の担当（サービスエージェント）が、トピックに書けるようにする
# このサービスエージェントは、Pub/Sub の通知先を初めて作ったときにできる。だから通知先のあとに付ける
resource "google_pubsub_topic_iam_member" "monitoring" {
  topic      = google_pubsub_topic.alerts.id
  role       = "roles/pubsub.publisher"
  member     = "serviceAccount:service-${data.google_project.this.number}@gcp-sa-monitoring-notification.iam.gserviceaccount.com"
  depends_on = [google_monitoring_notification_channel.pubsub]
}

resource "google_monitoring_notification_channel" "pubsub" {
  display_name = "uitho-kodama alerts (Pub/Sub)"
  type         = "pubsub"
  labels = {
    topic = google_pubsub_topic.alerts.id
  }
}

# 稼働時間チェックが、2か所以上から失敗したら
resource "google_monitoring_alert_policy" "uptime" {
  display_name = "uitho-kodama health に届かない"
  combiner     = "OR"
  conditions {
    display_name = "稼働時間チェックの失敗"
    condition_threshold {
      filter          = "metric.type=\"monitoring.googleapis.com/uptime_check/check_passed\" resource.type=\"uptime_url\" metric.label.check_id=\"${google_monitoring_uptime_check_config.health.uptime_check_id}\""
      comparison      = "COMPARISON_GT"
      threshold_value = 1
      duration        = "60s"
      aggregations {
        alignment_period     = "60s"
        per_series_aligner   = "ALIGN_NEXT_OLDER"
        cross_series_reducer = "REDUCE_COUNT_FALSE"
        group_by_fields      = ["resource.label.host"]
      }
    }
  }
  notification_channels = [google_monitoring_notification_channel.pubsub.id]
}
