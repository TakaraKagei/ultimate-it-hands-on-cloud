# 知らせる先：Pub/Sub（11章と同じ）。メールなどは各自で通知先を足す
resource "google_pubsub_topic" "alerts" {
  name = "${var.name}-security-alerts"
}

resource "google_pubsub_subscription" "alerts" {
  name                       = "${var.name}-security-alerts-read"
  topic                      = google_pubsub_topic.alerts.id
  message_retention_duration = "86400s"
}

resource "google_monitoring_notification_channel" "pubsub" {
  display_name = "${var.name} security alerts (Pub/Sub)"
  type         = "pubsub"
  labels = {
    topic = google_pubsub_topic.alerts.id
  }
}

resource "google_pubsub_topic_iam_member" "monitoring" {
  topic      = google_pubsub_topic.alerts.id
  role       = "roles/pubsub.publisher"
  member     = "serviceAccount:service-${data.google_project.this.number}@gcp-sa-monitoring-notification.iam.gserviceaccount.com"
  depends_on = [google_monitoring_notification_channel.pubsub]
}

locals {
  # すぐ知らせる操作（ログに基づくアラート）。管理アクティビティの監査ログは、既定で記録される
  rules = {
    key-danger = {
      title  = "あおば：鍵の版の無効化・破棄"
      filter = "logName:\"cloudaudit.googleapis.com%2Factivity\" AND protoPayload.serviceName=\"cloudkms.googleapis.com\" AND protoPayload.methodName=(\"DestroyCryptoKeyVersion\" OR \"UpdateCryptoKeyVersion\" OR \"SetIamPolicy\") AND protoPayload.resourceName:\"${var.key}\""
    }
    bucket-iam = {
      title  = "あおば：写真のバケットの権限の変更"
      filter = "logName:\"cloudaudit.googleapis.com%2Factivity\" AND protoPayload.methodName=\"storage.setIamPermissions\" AND resource.labels.bucket_name=\"${var.photos_bucket}\""
    }
  }
}

resource "google_monitoring_alert_policy" "detect" {
  for_each     = local.rules
  display_name = each.value.title
  combiner     = "OR"
  conditions {
    display_name = each.value.title
    condition_matched_log {
      filter = each.value.filter
      label_extractors = {
        who    = "EXTRACT(protoPayload.authenticationInfo.principalEmail)"
        method = "EXTRACT(protoPayload.methodName)"
      }
    }
  }
  alert_strategy {
    notification_rate_limit {
      period = "300s"
    }
    auto_close = "1800s"
  }
  notification_channels = [google_monitoring_notification_channel.pubsub.id]
}

output "log_bucket" { value = google_logging_project_bucket_config.audit.bucket_id }
output "alerts_subscription" { value = google_pubsub_subscription.alerts.name }
