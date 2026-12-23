terraform {
  backend "s3" {
    key          = "06-data/athena.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
