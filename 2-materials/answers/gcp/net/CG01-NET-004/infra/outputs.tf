output "instance" {
  value = google_compute_instance.probe.name
}

output "zone" {
  value = google_dns_managed_zone.internal.name
}
