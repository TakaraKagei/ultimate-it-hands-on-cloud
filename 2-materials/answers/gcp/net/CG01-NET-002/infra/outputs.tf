output "instance" {
  value = google_compute_instance.probe.name
}

output "data_bucket" {
  value = google_storage_bucket.data.name
}

output "outside_bucket" {
  value = google_storage_bucket.outside.name
}
