output "ip_address" {
  description = "ロードバランサーの IP アドレス"
  value       = google_compute_global_address.site.address
}

output "site_bucket" {
  value = google_storage_bucket.site.name
}

output "url_map" {
  description = "キャッシュの無効化（gcloud compute url-maps invalidate-cdn-cache）に使う"
  value       = google_compute_url_map.https.name
}
