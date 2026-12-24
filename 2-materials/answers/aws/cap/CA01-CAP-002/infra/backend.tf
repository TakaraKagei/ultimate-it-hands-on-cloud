# terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform {
  backend "s3" {
    key          = "16-cap/aws.tfstate"
    region       = "ap-northeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
