# 証憑のバケット（東京）：保持ポリシーで、決めた期間は上書きも削除もできない
resource "google_storage_bucket" "receipts" {
  name                        = "${var.name}-receipts-${random_id.suffix.hex}"
  location                    = "asia-northeast1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
  retention_policy {
    retention_period = var.retention_seconds
    is_locked        = false # 練習はロックしない。ロックは取り消せない（本番の証憑はロックする）
  }
}

# DB の書き出しを置くバケット（大阪）：乗っ取られても消されないように、保持ポリシーをかける
resource "google_storage_bucket" "exports" {
  name                        = "${var.name}-exports-${random_id.suffix.hex}"
  location                    = "asia-northeast2"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
  retention_policy {
    retention_period = var.retention_seconds
    is_locked        = false
  }
  lifecycle_rule {
    condition {
      age = 35
    }
    action {
      type = "Delete"
    }
  }
}

# Cloud SQL が書き出せるように、インスタンスのサービスアカウントに書く権限だけを与える
resource "google_storage_bucket_iam_member" "export_writer" {
  bucket = google_storage_bucket.exports.name
  role   = "roles/storage.objectCreator"
  member = "serviceAccount:${google_sql_database_instance.journal.service_account_email_address}"
}
