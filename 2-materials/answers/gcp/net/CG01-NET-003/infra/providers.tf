provider "aws" {
  region = "ap-northeast-1"
  default_tags {
    tags = {
      project = "uitho-cloud"
      lesson  = "13-net"
    }
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = "asia-northeast1"
  zone    = "asia-northeast1-a"
  default_labels = {
    project = "uitho-cloud"
    lesson  = "13-net"
  }
}
