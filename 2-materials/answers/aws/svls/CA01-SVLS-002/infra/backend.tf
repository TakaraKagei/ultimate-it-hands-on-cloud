# terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform {
  backend "s3" {
    key          = "04-svls/aws.tfstate"
    region       = "ap-northeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
