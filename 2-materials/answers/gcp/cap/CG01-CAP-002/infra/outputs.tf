# cloudfunctions.net の URL は、後ろに関数の名前が付く。run.app の URL を使う
output "url" {
  value = google_cloudfunctions2_function.app.service_config[0].uri
}

output "database" {
  value = google_firestore_database.main.name
}

output "function" {
  value = google_cloudfunctions2_function.app.name
}
