resource "random_id" "db" {
  byte_length = 2 # Cloud SQL のインスタンス名は、消してから約1週間は使い直せない
}

resource "google_sql_database_instance" "main" {
  name                = "${var.name}-${random_id.db.hex}"
  database_version    = "POSTGRES_17"
  region              = var.region
  deletion_protection = false # 本番では true（練習では、その日のうちに消す）

  settings {
    edition           = "ENTERPRISE"
    tier              = var.db_tier
    availability_type = var.db_availability
    disk_type         = "PD_SSD"
    disk_size         = 10
    disk_autoresize   = true

    ip_configuration {
      ipv4_enabled    = false # 公開 IP を持たない
      private_network = google_compute_network.main.id
      ssl_mode        = "ENCRYPTED_ONLY"
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      start_time                     = "17:00" # UTC。日本時間 2:00
      transaction_log_retention_days = 7
      backup_retention_settings {
        retained_backups = 7
      }
    }

    maintenance_window {
      day  = 7 # 日曜（UTC）18時 = 日本時間 月曜 3時
      hour = 18
    }

    user_labels = {
      project = "uitho-cloud"
      lesson  = "02-tier"
    }
  }

  depends_on = [google_service_networking_connection.sql]
}

resource "google_sql_database" "shop" {
  name     = "shop"
  instance = google_sql_database_instance.main.name
}

# パスワードは、apply のときだけ作る（ephemeral）。状態ファイルにもプランにも残らない
ephemeral "random_password" "db" {
  length  = 32
  special = false
}

resource "google_secret_manager_secret" "db_password" {
  secret_id = "${var.name}-db-password"
  replication {
    user_managed {
      replicas {
        location = var.region
      }
    }
  }
}

resource "google_secret_manager_secret_version" "db_password" {
  secret                 = google_secret_manager_secret.db_password.id
  secret_data_wo         = ephemeral.random_password.db.result
  secret_data_wo_version = 1 # パスワードを変えるときは、この番号を上げる（google_sql_user も同じ）
}

resource "google_sql_user" "app" {
  name                = "shopapp"
  instance            = google_sql_database_instance.main.name
  password_wo         = ephemeral.random_password.db.result
  password_wo_version = 1
}
