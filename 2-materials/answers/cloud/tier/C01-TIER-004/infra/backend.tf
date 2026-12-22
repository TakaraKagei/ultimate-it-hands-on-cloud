# terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform {
  backend "gcs" {
    prefix = "02-tier"
  }
}
