provider "aws" {
  region = "ap-northeast-1"
  default_tags {
    tags = {
      project = "uitho-cloud"
      lesson  = "10-k8s"
    }
  }
}
