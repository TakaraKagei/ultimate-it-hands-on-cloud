terraform {
  backend "s3" {
    key          = "11-ops/monitoring.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
