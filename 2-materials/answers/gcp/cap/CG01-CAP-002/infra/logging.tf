# アクセスの記録を1年残すログのバケット（_Default は30日なので、このシステムの分だけ別に残す）
resource "google_logging_project_bucket_config" "app" {
  project        = var.project_id
  location       = var.region
  bucket_id      = var.name
  retention_days = var.log_retention_days
}

resource "google_logging_project_sink" "app" {
  name        = var.name
  destination = "logging.googleapis.com/${google_logging_project_bucket_config.app.id}"
  filter      = "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"${var.name}\""
}
