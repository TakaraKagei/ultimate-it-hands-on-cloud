terraform {
  backend "s3" {
    key          = "12-sec/audit.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
