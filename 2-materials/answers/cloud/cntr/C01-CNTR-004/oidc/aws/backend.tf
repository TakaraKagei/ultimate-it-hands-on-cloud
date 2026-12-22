# terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform {
  backend "s3" {
    key          = "03-cntr/oidc-aws.tfstate"
    region       = "ap-northeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
