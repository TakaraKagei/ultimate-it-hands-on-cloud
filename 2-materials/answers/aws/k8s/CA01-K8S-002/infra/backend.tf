terraform {
  backend "s3" {
    key          = "10-k8s/eks.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
