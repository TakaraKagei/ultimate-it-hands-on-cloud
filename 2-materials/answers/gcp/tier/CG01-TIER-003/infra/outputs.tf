output "url" {
  value = "http://${google_compute_global_address.app.address}"
}

output "db_instance" {
  value = google_sql_database_instance.main.name
}

output "mig" {
  value = google_compute_region_instance_group_manager.app.name
}
