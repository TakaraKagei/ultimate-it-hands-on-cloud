# こだまEC の API：Cloud Run
resource "google_cloud_run_v2_service" "api" {
  name                = "uitho-kodama-api"
  location            = "asia-northeast1"
  deletion_protection = false
  ingress             = "INGRESS_TRAFFIC_ALL"

  template {
    scaling {
      max_instance_count = 3
    }
    containers {
      image = var.image
      resources {
        limits = { cpu = "1", memory = "512Mi" }
      }
      env {
        name  = "RELEASE"
        value = "2027.07.1"
      }
      env {
        name  = "FAULT_RATE"
        value = "0"
      }
      env {
        name  = "SLOW_MS"
        value = "0"
      }
    }
  }
  # 演習では、環境変数を gcloud で切り替える。Terraform が毎回元に戻そうとしないようにする
  lifecycle {
    ignore_changes = [template[0].containers[0].env, client, client_version]
  }
}

# 誰でも呼べる API にする（ネットショップの API なので）
resource "google_cloud_run_v2_service_iam_member" "public" {
  name     = google_cloud_run_v2_service.api.name
  location = google_cloud_run_v2_service.api.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

output "url" {
  value = google_cloud_run_v2_service.api.uri
}
