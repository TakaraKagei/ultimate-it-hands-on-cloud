resource "google_compute_backend_bucket" "site" {
  name             = "${var.name}-backend-${random_id.suffix.hex}"
  bucket_name      = google_storage_bucket.site.name
  enable_cdn       = true
  compression_mode = "AUTOMATIC"

  cdn_policy {
    # 非公開のバケットの応答は、キャッシュしない印（no-cache）付きで返るので、すべてをキャッシュする設定にする。
    # FORCE_CACHE_ALL では、max_ttl は使われず、default_ttl がすべてのファイルに効く（CSS も60秒になる）
    cache_mode  = "FORCE_CACHE_ALL"
    default_ttl = var.html_ttl
    client_ttl  = var.html_ttl
  }

  # セキュリティヘッダー（R9）
  custom_response_headers = [
    "Strict-Transport-Security: max-age=31536000; includeSubDomains",
    "X-Content-Type-Options: nosniff",
    "X-Frame-Options: DENY",
    "Referrer-Policy: strict-origin-when-cross-origin",
    "Content-Security-Policy: default-src 'self'; frame-ancestors 'none'",
  ]
}

resource "google_compute_global_address" "site" {
  name = "${var.name}-ip-${random_id.suffix.hex}"
}

# 練習用の自己署名の証明書。本番では、市のドメインで Google マネージドの証明書を使う
resource "tls_private_key" "site" {
  algorithm = "RSA"
  rsa_bits  = 2048
}

resource "tls_self_signed_cert" "site" {
  private_key_pem       = tls_private_key.site.private_key_pem
  validity_period_hours = 24
  allowed_uses          = ["key_encipherment", "digital_signature", "server_auth"]
  subject {
    common_name = "bousai.minato.example"
  }
}

resource "google_compute_ssl_certificate" "site" {
  name_prefix = "${var.name}-cert-"
  certificate = tls_self_signed_cert.site.cert_pem
  private_key = tls_private_key.site.private_key_pem
  lifecycle {
    create_before_destroy = true
  }
}

# HTTPS：バックエンドバケットへ
resource "google_compute_url_map" "https" {
  name            = "${var.name}-https-${random_id.suffix.hex}"
  default_service = google_compute_backend_bucket.site.id
}

resource "google_compute_target_https_proxy" "site" {
  name             = "${var.name}-https-proxy-${random_id.suffix.hex}"
  url_map          = google_compute_url_map.https.id
  ssl_certificates = [google_compute_ssl_certificate.site.id]
}

resource "google_compute_global_forwarding_rule" "https" {
  name                  = "${var.name}-https-${random_id.suffix.hex}"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.site.id
  port_range            = "443"
  target                = google_compute_target_https_proxy.site.id
}

# HTTP：HTTPS に転送するだけ（R5）
resource "google_compute_url_map" "redirect" {
  name = "${var.name}-redirect-${random_id.suffix.hex}"
  default_url_redirect {
    https_redirect         = true
    redirect_response_code = "MOVED_PERMANENTLY_DEFAULT"
    strip_query            = false
  }
}

resource "google_compute_target_http_proxy" "redirect" {
  name    = "${var.name}-http-proxy-${random_id.suffix.hex}"
  url_map = google_compute_url_map.redirect.id
}

resource "google_compute_global_forwarding_rule" "http" {
  name                  = "${var.name}-http-${random_id.suffix.hex}"
  load_balancing_scheme = "EXTERNAL_MANAGED"
  ip_address            = google_compute_global_address.site.id
  port_range            = "80"
  target                = google_compute_target_http_proxy.redirect.id
}
