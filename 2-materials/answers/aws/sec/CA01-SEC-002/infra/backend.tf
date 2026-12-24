terraform {
  backend "s3" {
    key          = "12-sec/kms.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
