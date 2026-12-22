resource "google_compute_backend_service" "app" {
  name                  = "${var.name}-app"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  protocol              = "HTTP"
  port_name             = "http"
  timeout_sec           = 30
  health_checks         = [google_compute_health_check.app.id]

  backend {
    group           = google_compute_region_instance_group_manager.app.instance_group
    balancing_mode  = "UTILIZATION"
    capacity_scaler = 1.0
  }

  log_config {
    enable      = true
    sample_rate = 1.0
  }
}

resource "google_compute_url_map" "app" {
  name            = "${var.name}-app"
  default_service = google_compute_backend_service.app.id
}

resource "google_compute_target_http_proxy" "app" {
  name    = "${var.name}-app"
  url_map = google_compute_url_map.app.id
}

resource "google_compute_global_address" "app" {
  name = "${var.name}-app"
}

# 練習ではドメインがないので HTTP。本番では Google マネージドの証明書で HTTPS にする
resource "google_compute_global_forwarding_rule" "app" {
  name                  = "${var.name}-app"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.app.id
  port_range            = "80"
  target                = google_compute_target_http_proxy.app.id
}
