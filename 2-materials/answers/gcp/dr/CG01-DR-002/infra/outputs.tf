output "instance" {
  value = google_sql_database_instance.journal.name
}

output "db_ip" {
  value = google_sql_database_instance.journal.public_ip_address
}

output "db_password" {
  value     = random_password.db.result
  sensitive = true # 画面には出ない。terraform output -raw db_password で、使うときだけ取り出す
}

output "receipts_bucket" {
  value = google_storage_bucket.receipts.name
}

output "exports_bucket" {
  value = google_storage_bucket.exports.name
}
