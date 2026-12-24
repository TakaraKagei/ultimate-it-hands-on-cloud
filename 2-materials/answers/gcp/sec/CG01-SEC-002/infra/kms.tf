data "google_project" "this" {}
data "google_client_openid_userinfo" "me" {}

resource "random_id" "suffix" {
  byte_length = 3
}

# キーリングと鍵は、消せない（名前が残り続ける）。料金がかかるのは、有効な鍵の版だけ
resource "google_kms_key_ring" "this" {
  name     = "${var.name}-${random_id.suffix.hex}"
  location = "asia-northeast1"
}

resource "google_kms_crypto_key" "data" {
  name                       = "patient-data"
  key_ring                   = google_kms_key_ring.this.id
  rotation_period            = var.key_rotation
  destroy_scheduled_duration = var.destroy_after
  labels                     = { project = "uitho-cloud", lesson = "12-sec" }
}

# 鍵を「管理する人」：鍵の設定は変えられるが、暗号化・復号はできない
resource "google_service_account" "key_admin" {
  account_id   = "${var.name}-key-admin"
  display_name = "あおば：鍵を管理する人"
}

resource "google_kms_crypto_key_iam_member" "admin" {
  crypto_key_id = google_kms_crypto_key.data.id
  role          = "roles/cloudkms.admin"
  member        = google_service_account.key_admin.member
}

# 鍵を使うもの：Cloud Storage と Secret Manager のサービスエージェント（人やアプリではない）
data "google_storage_project_service_account" "gcs" {}

resource "google_project_service_identity" "secretmanager" {
  provider = google-beta
  service  = "secretmanager.googleapis.com"
}

resource "google_kms_crypto_key_iam_member" "users" {
  for_each = {
    gcs = data.google_storage_project_service_account.gcs.member
    sm  = google_project_service_identity.secretmanager.member
  }
  crypto_key_id = google_kms_crypto_key.data.id
  role          = "roles/cloudkms.cryptoKeyEncrypterDecrypter"
  member        = each.value
}
