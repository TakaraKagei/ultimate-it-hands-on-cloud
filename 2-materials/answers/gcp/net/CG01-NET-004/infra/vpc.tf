# 外の IP アドレスを持たないサーバー（02 と同じ作り）。名前を引くのはメタデータサーバー（169.254.169.254）
resource "google_compute_network" "main" {
  name                    = "${var.name}-dns"
  auto_create_subnetworks = false
}

resource "google_compute_subnetwork" "app" {
  name          = "${var.name}-dns"
  network       = google_compute_network.main.id
  region        = "asia-northeast1"
  ip_cidr_range = "10.16.0.0/22"
}

resource "google_compute_instance" "probe" {
  name         = "${var.name}-dns-probe"
  machine_type = "e2-micro"
  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = 10
    }
  }
  network_interface {
    subnetwork = google_compute_subnetwork.app.id
  }
  shielded_instance_config {
    enable_secure_boot = true
  }
  metadata = {
    dnsprobe-py    = file("${path.module}/../probe/dnsprobe.py")
    startup-script = <<-EOT
      #!/bin/bash
      curl -s -H "Metadata-Flavor: Google" \
        "http://metadata.google.internal/computeMetadata/v1/instance/attributes/dnsprobe-py" > /opt/dnsprobe.py
      systemd-run --unit=dnsprobe python3 /opt/dnsprobe.py --loop --console /dev/ttyS0 \
        api.factory.${var.zone} db.factory.${var.zone} nothing.${var.zone} \
        api.${var.shadow_zone} www.${var.shadow_zone} ${var.shadow_zone} cloud.google.com
    EOT
  }
}
