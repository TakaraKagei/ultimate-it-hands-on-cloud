# 本番の VPC。カスタムモードで、範囲を自分で決める
resource "google_compute_network" "prod" {
  name                    = "${var.name}-prod"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "app" {
  name                     = "${var.name}-app"
  network                  = google_compute_network.prod.id
  region                   = "asia-northeast1"
  ip_cidr_range            = "10.16.0.0/22"
  private_ip_google_access = var.private_google_access
}

# 管理者が入るときは、IAP の TCP 転送からだけ（外の IP アドレスは持たせない）
resource "google_compute_firewall" "ssh_from_iap" {
  name          = "${var.name}-ssh-from-iap"
  network       = google_compute_network.prod.id
  direction     = "INGRESS"
  source_ranges = ["35.235.240.0/20"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}
