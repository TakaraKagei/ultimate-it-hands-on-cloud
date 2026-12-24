data "google_project" "this" {}

resource "random_id" "suffix" {
  byte_length = 3
}

# データアクセスの監査ログ（既定では記録されない）。だれが写真・鍵・秘密の値を読んだか
# 注意：google_project_iam_audit_config は、そのサービスの設定を丸ごと置き換える
resource "google_project_iam_audit_config" "data_access" {
  for_each = toset(["storage.googleapis.com", "cloudkms.googleapis.com", "secretmanager.googleapis.com"])
  project  = var.project_id
  service  = each.key
  audit_log_config {
    log_type = "DATA_READ"
  }
  audit_log_config {
    log_type = "DATA_WRITE"
  }
}

# 記録の置き場所：Cloud Logging のバケット。決めた日数だけ残す（教材ではロックしない）
resource "google_logging_project_bucket_config" "audit" {
  project        = var.project_id
  location       = "asia-northeast1"
  bucket_id      = "${var.name}-audit-${random_id.suffix.hex}"
  retention_days = var.retention_days
  locked         = false
  description    = "あおば内科クリニックの監査ログ"
}

locals {
  audit_filter = join(" AND ", [
    "logName:\"cloudaudit.googleapis.com\"",
    "(protoPayload.resourceName:\"${var.photos_bucket}\" OR protoPayload.serviceName=\"cloudkms.googleapis.com\" OR protoPayload.serviceName=\"secretmanager.googleapis.com\" OR protoPayload.methodName:\"SetIamPolicy\")",
  ])
}

resource "google_logging_project_sink" "audit" {
  name        = "${var.name}-audit"
  destination = "logging.googleapis.com/${google_logging_project_bucket_config.audit.id}"
  filter      = local.audit_filter
}
