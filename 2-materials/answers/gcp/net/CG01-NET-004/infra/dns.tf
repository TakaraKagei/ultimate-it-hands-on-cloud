# 社内だけの名前：この VPC からだけ見える限定公開ゾーン
resource "google_dns_managed_zone" "internal" {
  name       = "${var.name}-internal"
  dns_name   = "${var.zone}."
  visibility = "private"
  private_visibility_config {
    networks {
      network_url = google_compute_network.main.id
    }
  }
  force_destroy = true
}

resource "google_dns_record_set" "api" {
  managed_zone = google_dns_managed_zone.internal.name
  name         = "api.factory.${var.zone}."
  type         = "A"
  ttl          = 60
  rrdatas      = [google_compute_instance.probe.network_interface[0].network_ip]
}

# 別名（CNAME）：db を api に向ける
resource "google_dns_record_set" "db" {
  managed_zone = google_dns_managed_zone.internal.name
  name         = "db.factory.${var.zone}."
  type         = "CNAME"
  ttl          = 60
  rrdatas      = ["api.factory.${var.zone}."]
}

# 公開されている名前と同じ名前のゾーン：VPC の中では、公開の名前が見えなくなる
resource "google_dns_managed_zone" "shadow" {
  count      = var.shadow_zone == "" ? 0 : 1
  name       = "${var.name}-shadow"
  dns_name   = "${var.shadow_zone}."
  visibility = "private"
  private_visibility_config {
    networks {
      network_url = google_compute_network.main.id
    }
  }
  force_destroy = true
}

resource "google_dns_record_set" "shadow_api" {
  count        = var.shadow_zone == "" ? 0 : 1
  managed_zone = google_dns_managed_zone.shadow[0].name
  name         = "api.${var.shadow_zone}."
  type         = "A"
  ttl          = 60
  rrdatas      = ["10.16.0.100"]
}
