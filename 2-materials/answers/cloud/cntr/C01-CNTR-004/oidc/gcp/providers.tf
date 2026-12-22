provider "google" {
  project = var.project_id
  region  = "asia-northeast1"
  default_labels = {
    project = "uitho-cloud"
    lesson  = "03-cntr"
  }
}
