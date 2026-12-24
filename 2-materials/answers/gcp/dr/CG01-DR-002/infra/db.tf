# 仕訳のデータベース（練習なので小さく、手元の PC からだけつなげる）
resource "random_id" "suffix" {
  byte_length = 3
}

resource "random_password" "db" {
  length  = 24
  special = false
}

resource "google_sql_database_instance" "journal" {
  name                = "${var.name}-journal-${random_id.suffix.hex}" # 消した名前は、しばらく使えない
  database_version    = "POSTGRES_18"
  region              = "asia-northeast1"
  deletion_protection = false
  settings {
    tier              = "db-f1-micro"
    edition           = "ENTERPRISE"
    availability_type = "ZONAL"
    disk_size         = 10
    backup_configuration {
      enabled                        = true
      start_time                     = "18:00" # UTC。日本時間の 3:00
      location                       = "asia-northeast2" # バックアップの置き場所を大阪に
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
      backup_retention_settings {
        retained_backups = 7
      }
    }
    ip_configuration {
      ipv4_enabled = true
      ssl_mode     = "ENCRYPTED_ONLY"
      authorized_networks {
        name  = "my-pc"
        value = "${var.my_ip}/32"
      }
    }
    user_labels = {
      backup = "daily"
    }
  }
}

resource "google_sql_database" "journal" {
  name     = "journal"
  instance = google_sql_database_instance.journal.name
}

resource "google_sql_user" "iroha" {
  name     = "iroha"
  instance = google_sql_database_instance.journal.name
  password = random_password.db.result
}
