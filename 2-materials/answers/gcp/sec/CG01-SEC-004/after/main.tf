# あおば内科クリニック：レビューで直した Terraform（CG01-SEC-004）
# terraform plan は、認証情報なしで動くようにしてある（Google Cloud には何も作らない）

terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.0"
    }
  }
}

provider "google" {
  project      = "aoba-clinic-xxxxxx"
  region       = "asia-northeast1"
  access_token = "plan-only"
}

# 患者さんのデータを守る鍵（02 と同じ考え方）
resource "google_kms_key_ring" "aoba" {
  name     = "aoba"
  location = "asia-northeast1"
}

resource "google_kms_crypto_key" "data" {
  name            = "patient-data"
  key_ring        = google_kms_key_ring.aoba.id
  rotation_period = "7776000s"
}

# 保険証の写真：公開をやめ、アプリが署名付き URL で見せる（だれでも見られる権限は消した）
resource "google_storage_bucket" "photos" {
  name                        = "aoba-photos-example"
  location                    = "asia-northeast1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  encryption {
    default_kms_key_name = google_kms_crypto_key.data.id
  }
}

# 予約のデータベース：外の IP アドレスを持たせず、VPC の中だけでつなぐ。TLS を必須に
resource "google_compute_network" "aoba" {
  name                    = "aoba-vpc"
  auto_create_subnetworks = false
}

resource "google_sql_database_instance" "reservations" {
  name             = "aoba-reservations"
  database_version = "POSTGRES_16"
  region           = "asia-northeast1"
  settings {
    tier = "db-f1-micro"
    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.aoba.id
      ssl_mode        = "ENCRYPTED_ONLY"
    }
    database_flags {
      name  = "cloudsql.iam_authentication"
      value = "on"
    }
  }
  deletion_protection = true
}

# パスワードを持たない利用者：アプリのサービスアカウントで、IAM のデータベース認証
resource "google_sql_user" "app" {
  name     = trimsuffix(google_service_account.app.email, ".gserviceaccount.com")
  instance = google_sql_database_instance.reservations.name
  type     = "CLOUD_IAM_SERVICE_ACCOUNT"
}

# 入口：HTTPS だけ。管理の SSH は IAP（Identity-Aware Proxy）の範囲からだけ
resource "google_compute_firewall" "https" {
  name          = "aoba-allow-https"
  network       = google_compute_network.aoba.name
  source_ranges = ["0.0.0.0/0"]
  allow {
    protocol = "tcp"
    ports    = ["443"]
  }
}

resource "google_compute_firewall" "ssh" {
  name          = "aoba-allow-ssh-from-iap"
  network       = google_compute_network.aoba.name
  source_ranges = ["35.235.240.0/20"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

# アプリの権限：写真のバケットと、データベースへの接続だけ。キーは作らない（サービスに付けて使う）
resource "google_service_account" "app" {
  account_id = "aoba-app"
}

resource "google_storage_bucket_iam_member" "app" {
  bucket = google_storage_bucket.photos.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.app.email}"
}

resource "google_project_iam_member" "app" {
  project = "aoba-clinic-xxxxxx"
  role    = "roles/cloudsql.client"
  member  = "serviceAccount:${google_service_account.app.email}"
}
