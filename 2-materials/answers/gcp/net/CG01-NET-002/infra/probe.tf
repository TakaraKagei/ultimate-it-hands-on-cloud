# VPC の中から、どこに届くかを試すサーバー。外の IP アドレスは持たない
resource "google_service_account" "probe" {
  account_id   = "${var.name}-probe"
  display_name = "13-net の確かめ用"
}

resource "google_storage_bucket_iam_member" "probe" {
  for_each = { data = google_storage_bucket.data.name, outside = google_storage_bucket.outside.name }
  bucket   = each.value
  role     = "roles/storage.objectViewer"
  member   = "serviceAccount:${google_service_account.probe.email}"
}

resource "google_compute_instance" "probe" {
  name         = "${var.name}-probe"
  machine_type = "e2-micro"

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = 10
    }
  }

  network_interface {
    subnetwork = google_compute_subnetwork.app.id
    # access_config を書かない ＝ 外の IP アドレスを持たない
  }

  shielded_instance_config {
    enable_secure_boot = true
  }

  service_account {
    email  = google_service_account.probe.email
    scopes = ["cloud-platform"]
  }

  metadata = {
    probe-py       = file("${path.module}/../probe/probe.py")
    data-bucket    = google_storage_bucket.data.name
    outside-bucket = google_storage_bucket.outside.name
    # 起動したら probe.py を取り出し、ずっと動かす（結果はシリアルポートに出る）
    startup-script = <<-EOT
      #!/bin/bash
      curl -s -H "Metadata-Flavor: Google" \
        "http://metadata.google.internal/computeMetadata/v1/instance/attributes/probe-py" > /opt/probe.py
      systemd-run --unit=probe python3 /opt/probe.py --loop
    EOT
  }
}
