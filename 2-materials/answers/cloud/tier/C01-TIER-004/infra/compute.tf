resource "google_service_account" "app" {
  account_id   = "${var.name}-app"
  display_name = "Maruyama shop app VMs"
}

# 秘密は、このパスワードだけを読める
resource "google_secret_manager_secret_iam_member" "app" {
  secret_id = google_secret_manager_secret.db_password.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.app.email}"
}

resource "google_project_iam_member" "app_logs" {
  for_each = toset(["roles/logging.logWriter", "roles/monitoring.metricWriter"])
  project  = var.project_id
  role     = each.value
  member   = "serviceAccount:${google_service_account.app.email}"
}

resource "google_compute_instance_template" "app" {
  name_prefix  = "${var.name}-"
  machine_type = var.machine_type
  tags         = ["shop-app"]

  disk {
    source_image = "debian-cloud/debian-12"
    disk_size_gb = 10
    boot         = true
  }

  network_interface {
    subnetwork = google_compute_subnetwork.app.id
    # access_config を書かない = 外部 IP を持たない
  }

  service_account {
    email  = google_service_account.app.email
    scopes = ["cloud-platform"] # 権限は IAM の役割で絞る
  }

  shielded_instance_config {
    enable_secure_boot = true
  }

  metadata = {
    enable-oslogin = "TRUE"
    app-py         = file("${path.module}/../../app/app.py")
    db-ca          = google_sql_database_instance.main.server_ca_cert[0].cert
    db-host        = google_sql_database_instance.main.private_ip_address
    db-secret      = google_secret_manager_secret.db_password.secret_id
    startup-script = file("${path.module}/startup.sh")
  }

  lifecycle {
    create_before_destroy = true
  }
}

# ロードバランサー用：データベースまで確かめる（深い）。落ちたサーバーには振り分けない
resource "google_compute_health_check" "app" {
  name                = "${var.name}-app"
  check_interval_sec  = 10
  timeout_sec         = 5
  healthy_threshold   = 2
  unhealthy_threshold = 3
  http_health_check {
    port         = 8080
    request_path = "/health"
  }
}

# 自動修復用：アプリのプロセスが 8080 番で待っているかだけを確かめる（浅い）
# 深いヘルスチェックで自動修復すると、データベースが止まったときに全台を作り直してしまう
resource "google_compute_health_check" "autoheal" {
  name                = "${var.name}-autoheal"
  check_interval_sec  = 10
  timeout_sec         = 5
  healthy_threshold   = 2
  unhealthy_threshold = 6
  tcp_health_check {
    port = 8080
  }
}

# 地域（リージョン）のマネージドインスタンスグループ：VM を複数のゾーンに分けて置く
resource "google_compute_region_instance_group_manager" "app" {
  name               = "${var.name}-app"
  region             = var.region
  base_instance_name = "${var.name}-app"

  version {
    instance_template = google_compute_instance_template.app.id
  }

  named_port {
    name = "http"
    port = 8080
  }

  auto_healing_policies {
    health_check      = google_compute_health_check.autoheal.id
    initial_delay_sec = 300
  }

  update_policy {
    type                  = "PROACTIVE"
    minimal_action        = "REPLACE"
    max_surge_fixed       = 3 # ゾーンの数（3）以上にする
    max_unavailable_fixed = 0 # 入れ替えのあいだも、台数を減らさない
  }
}

resource "google_compute_region_autoscaler" "app" {
  name   = "${var.name}-app"
  region = var.region
  target = google_compute_region_instance_group_manager.app.id
  autoscaling_policy {
    min_replicas    = var.mig.min
    max_replicas    = var.mig.max
    cooldown_period = 120
    cpu_utilization {
      target = 0.6
    }
  }
}
