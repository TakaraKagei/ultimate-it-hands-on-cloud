output "bucket" { value = google_storage_bucket.photos.name }
output "key" { value = google_kms_crypto_key.data.id }
output "secret" { value = google_secret_manager_secret.sms.secret_id }
output "subscription" { value = google_pubsub_subscription.rotate.name }
output "app_sa" { value = google_service_account.app.email }
output "viewer_sa" { value = google_service_account.viewer.email }
output "key_admin_sa" { value = google_service_account.key_admin.email }
