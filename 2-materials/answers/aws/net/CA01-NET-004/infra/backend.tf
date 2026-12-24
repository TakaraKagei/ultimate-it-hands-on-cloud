terraform {
  backend "s3" {
    key          = "13-net/dns.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
