provider "google" {
  project = var.project_id
  region  = var.region
  default_labels = {
    project = "uitho-cloud"
    lesson  = "16-cap"
    system  = "aoba-sodai"
  }
}
