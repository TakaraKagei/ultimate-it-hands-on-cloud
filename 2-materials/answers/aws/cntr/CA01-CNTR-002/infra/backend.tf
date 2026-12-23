# terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform {
  backend "s3" {
    key          = "03-cntr/terraform.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
