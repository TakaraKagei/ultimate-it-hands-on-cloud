# バケットの名前は、init のときに渡す：
#   terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform {
  backend "gcs" {
    prefix = "13-net/private"
  }
}
