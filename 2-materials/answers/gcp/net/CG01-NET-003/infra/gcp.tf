# Google Cloud 側：カスタムモードの VPC と、相手を試すサーバー
resource "google_compute_network" "main" {
  name                    = "${var.name}-vpn-gcp"
  auto_create_subnetworks = false
  routing_mode            = "REGIONAL"
}

resource "google_compute_subnetwork" "main" {
  name          = "${var.name}-vpn-gcp"
  network       = google_compute_network.main.id
  region        = "asia-northeast1"
  ip_cidr_range = var.gcp_cidr
}

resource "google_compute_firewall" "from_aws" {
  name          = "${var.name}-vpn-from-aws"
  network       = google_compute_network.main.id
  source_ranges = [var.aws_cidr]
  allow {
    protocol = "tcp"
    ports    = ["8080"]
  }
  allow {
    protocol = "icmp"
  }
}

resource "google_compute_instance" "peer" {
  name         = "${var.name}-vpn-peer"
  machine_type = "e2-micro"
  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = 10
    }
  }
  network_interface {
    subnetwork = google_compute_subnetwork.main.id
    network_ip = local.gcp_peer_ip
  }
  shielded_instance_config {
    enable_secure_boot = true
  }
  metadata = {
    startup-script = templatefile("${path.module}/startup.sh.tftpl", {
      peer_py = file("${path.module}/../peer/peer.py")
      cloud   = "gcp"
      target  = local.aws_peer_ip
      console = "/dev/ttyS0"
    })
  }
}
