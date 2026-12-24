# あおば内科クリニック：委託先が3年前に書いた Terraform（このまま apply しない）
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

# 保険証の写真
resource "google_storage_bucket" "photos" {
  name                        = "aoba-photos-example"
  location                    = "asia-northeast1"
  uniform_bucket_level_access = false
}

resource "google_storage_bucket_iam_member" "public" {
  bucket = google_storage_bucket.photos.name
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}

# 予約のデータベース
resource "google_sql_database_instance" "reservations" {
  name             = "aoba-reservations"
  database_version = "POSTGRES_16"
  region           = "asia-northeast1"
  settings {
    tier = "db-f1-micro"
    ip_configuration {
      ipv4_enabled = true
      authorized_networks {
        name  = "anywhere"
        value = "0.0.0.0/0"
      }
    }
  }
  deletion_protection = false
}

resource "google_sql_user" "app" {
  name     = "aoba"
  instance = google_sql_database_instance.reservations.name
  password = "Aoba2024!"
}

# サーバーにログインするための入口
resource "google_compute_firewall" "ssh" {
  name          = "aoba-allow-ssh"
  network       = "default"
  source_ranges = ["0.0.0.0/0"]
  allow {
    protocol = "tcp"
    ports    = ["22", "443"]
  }
}

# アプリの権限
resource "google_service_account" "app" {
  account_id = "aoba-app"
}

resource "google_project_iam_member" "app" {
  project = "aoba-clinic-xxxxxx"
  role    = "roles/editor"
  member  = "serviceAccount:${google_service_account.app.email}"
}

resource "google_service_account_key" "app" {
  service_account_id = google_service_account.app.name
}
