resource "google_compute_network" "main" {
  name                    = var.name
  auto_create_subnetworks = false # 決まった範囲のサブネットを自分で作る
}

resource "google_compute_subnetwork" "app" {
  name                     = "${var.name}-app"
  network                  = google_compute_network.main.id
  region                   = var.region
  ip_cidr_range            = "10.30.0.0/24"
  private_ip_google_access = true # 外部 IP のない VM から、Google の API（Secret Manager など）を使う
}

# 外部 IP のない VM が、パッケージを取りに外へ出るための Cloud NAT
resource "google_compute_router" "main" {
  name    = var.name
  network = google_compute_network.main.id
  region  = var.region
}

resource "google_compute_router_nat" "main" {
  name                               = var.name
  router                             = google_compute_router.main.name
  region                             = var.region
  nat_ip_allocate_option             = "AUTO_ONLY"
  source_subnetwork_ip_ranges_to_nat = "ALL_SUBNETWORKS_ALL_IP_RANGES"
  log_config {
    enable = true
    filter = "ERRORS_ONLY"
  }
}

# ロードバランサーのヘルスチェックと、プロキシからの通信だけを 8080 番に通す
resource "google_compute_firewall" "lb_to_app" {
  name          = "${var.name}-lb-to-app"
  network       = google_compute_network.main.id
  direction     = "INGRESS"
  source_ranges = ["35.191.0.0/16", "130.211.0.0/22"]
  target_tags   = ["shop-app"]
  allow {
    protocol = "tcp"
    ports    = ["8080"]
  }
}

# SSH は IAP（Identity-Aware Proxy）からだけ。インターネットからの 22 番は開けない
resource "google_compute_firewall" "iap_ssh" {
  name          = "${var.name}-iap-ssh"
  network       = google_compute_network.main.id
  direction     = "INGRESS"
  source_ranges = ["35.235.240.0/20"]
  target_tags   = ["shop-app"]
  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

# Cloud SQL をプライベート IP で使うための「プライベートサービスアクセス」
resource "google_compute_global_address" "sql_range" {
  name          = "${var.name}-sql-range"
  purpose       = "VPC_PEERING"
  address_type  = "INTERNAL"
  prefix_length = 20
  network       = google_compute_network.main.id
}

resource "google_service_networking_connection" "sql" {
  network                 = google_compute_network.main.id
  service                 = "servicenetworking.googleapis.com"
  reserved_peering_ranges = [google_compute_global_address.sql_range.name]

  # Cloud SQL を消した直後は、接続を消せない（まだ使われている扱いになる）。
  # そのときはピアリングだけを外して、VPC を消せるようにする
  deletion_policy = "REMOVE_PEERING"
}
