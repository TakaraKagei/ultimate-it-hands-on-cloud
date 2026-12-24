resource "random_id" "suffix" {
  byte_length = 3
}

# 関数のコードを置くバケット
resource "google_storage_bucket" "src" {
  name                        = "${var.name}-src-${random_id.suffix.hex}"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
}

data "archive_file" "src" {
  type        = "zip"
  source_dir  = "${path.module}/../src"
  output_path = "${path.module}/build/src.zip"
}

resource "google_storage_bucket_object" "src" {
  # 中身が変わると名前が変わり、関数が作り直される
  name   = "src-${data.archive_file.src.output_md5}.zip"
  bucket = google_storage_bucket.src.name
  source = data.archive_file.src.output_path
}

# 関数専用のサービスアカウント。このデータベースの読み書きだけ
resource "google_service_account" "fn" {
  account_id   = "${var.name}-fn"
  display_name = "aoba-sodai function"
}

resource "google_project_iam_member" "fn_firestore" {
  project = var.project_id
  role    = "roles/datastore.user"
  member  = "serviceAccount:${google_service_account.fn.email}"
  condition {
    title      = "only-${var.name}"
    expression = "resource.name == \"projects/${var.project_id}/databases/${var.name}\""
  }
}

resource "google_cloudfunctions2_function" "app" {
  name     = var.name
  location = var.region

  build_config {
    runtime     = "python313"
    entry_point = "entry"
    source {
      storage_source {
        bucket = google_storage_bucket.src.name
        object = google_storage_bucket_object.src.name
      }
    }
  }

  service_config {
    available_cpu                    = "1"
    available_memory                 = "512Mi"
    max_instance_request_concurrency = 80 # 1台で同時に80件まで（既定は1）
    min_instance_count               = 0
    max_instance_count               = var.max_instances
    timeout_seconds                  = 10
    service_account_email            = google_service_account.fn.email
    ingress_settings                 = "ALLOW_ALL"
    environment_variables = {
      DATABASE = google_firestore_database.main.name
    }
  }

  depends_on = [google_project_service.api, google_project_iam_member.fn_firestore]
}

# だれでも呼べるようにする（市民の画面から呼ぶ API）
resource "google_cloud_run_service_iam_member" "public" {
  location = var.region
  service  = google_cloudfunctions2_function.app.service_config[0].service
  role     = "roles/run.invoker"
  member   = "allUsers"
}
