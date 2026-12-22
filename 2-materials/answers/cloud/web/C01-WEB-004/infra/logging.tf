# ---- アクセスの記録を90日残す（R8） ----
# ロードバランサーの記録は、何もしなくても Cloud Logging の _Default（30日）に入る。
# 90日残すために、専用のログバケットを作り、シンクでこのサイトの記録だけを送る。
resource "google_logging_project_bucket_config" "access" {
  project        = var.project_id
  location       = "asia-northeast1"
  bucket_id      = "${var.name}-access-${random_id.suffix.hex}"
  retention_days = var.log_retention_days
}

resource "google_logging_project_sink" "access" {
  name        = "${var.name}-access-${random_id.suffix.hex}"
  destination = "logging.googleapis.com/${google_logging_project_bucket_config.access.id}"
  filter      = "resource.type=\"http_load_balancer\" AND resource.labels.forwarding_rule_name=\"${google_compute_global_forwarding_rule.https.name}\""
}
