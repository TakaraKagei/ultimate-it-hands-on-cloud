locals {
  services = ["cloudfunctions.googleapis.com", "run.googleapis.com", "cloudbuild.googleapis.com",
  "artifactregistry.googleapis.com", "firestore.googleapis.com", "monitoring.googleapis.com", "logging.googleapis.com"]
}

# 使う API を有効にする。destroy しても無効にしない（ほかのものが使っているかもしれない）
resource "google_project_service" "api" {
  for_each           = toset(local.services)
  service            = each.value
  disable_on_destroy = false
}
