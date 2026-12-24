terraform {
  backend "s3" {
    key          = "13-net/private.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
