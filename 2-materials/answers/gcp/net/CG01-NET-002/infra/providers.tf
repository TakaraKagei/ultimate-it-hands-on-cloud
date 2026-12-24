provider "google" {
  project = var.project_id
  region  = "asia-northeast1"
  zone    = "asia-northeast1-a"
  default_labels = {
    project = "uitho-cloud"
    lesson  = "13-net"
  }
}
