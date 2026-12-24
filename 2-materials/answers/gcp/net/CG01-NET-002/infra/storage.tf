resource "random_id" "suffix" {
  byte_length = 3
}

resource "google_storage_bucket" "data" {
  name                        = "${var.name}-data-${random_id.suffix.hex}"
  location                    = "asia-northeast1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
}

# ほかのバケット（持ち出し先の例）
resource "google_storage_bucket" "outside" {
  name                        = "${var.name}-outside-${random_id.suffix.hex}"
  location                    = "asia-northeast1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
}

resource "google_storage_bucket_object" "hello" {
  for_each = { data = google_storage_bucket.data.name, outside = google_storage_bucket.outside.name }
  bucket   = each.value
  name     = "hello.txt"
  content  = each.key
}
