provider "aws" {
  region = "ap-northeast-1"
  default_tags {
    tags = {
      project = "uitho-cloud"
      lesson  = "03-cntr"
    }
  }
}
