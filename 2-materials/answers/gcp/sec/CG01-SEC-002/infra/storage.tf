# 保険証の写真。公開を止め、自分の鍵（CMEK）で暗号化する
resource "google_storage_bucket" "photos" {
  name                        = "${var.name}-photos-${random_id.suffix.hex}"
  location                    = "asia-northeast1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
  encryption {
    default_kms_key_name = google_kms_crypto_key.data.id
  }
  depends_on = [google_kms_crypto_key_iam_member.users]
}

# アプリ：写真の読み書きと、秘密の値の読み取り
resource "google_service_account" "app" {
  account_id   = "${var.name}-app"
  display_name = "あおば：予約アプリ"
}

resource "google_storage_bucket_iam_member" "app" {
  bucket = google_storage_bucket.photos.name
  role   = "roles/storage.objectUser"
  member = google_service_account.app.member
}

# 写真を見るだけの人（受付）。鍵の権限は持たない
resource "google_service_account" "viewer" {
  account_id   = "${var.name}-viewer"
  display_name = "あおば：写真を見るだけ（鍵の権限なし）"
}

resource "google_storage_bucket_iam_member" "viewer" {
  bucket = google_storage_bucket.photos.name
  role   = "roles/storage.objectViewer"
  member = google_service_account.viewer.member
}

# 確かめるために、自分がこれらのサービスアカウントになりすませるようにする（教材だけ）
resource "google_service_account_iam_member" "me" {
  for_each           = { app = google_service_account.app.name, viewer = google_service_account.viewer.name, key_admin = google_service_account.key_admin.name }
  service_account_id = each.value
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = "user:${data.google_client_openid_userinfo.me.email}"
}
