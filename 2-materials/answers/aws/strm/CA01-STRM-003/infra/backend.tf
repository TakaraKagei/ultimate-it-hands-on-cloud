terraform {
  backend "s3" {
    key          = "07-strm/detect-aws.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
