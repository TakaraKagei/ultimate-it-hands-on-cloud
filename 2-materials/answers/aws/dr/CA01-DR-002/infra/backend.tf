# バケットの名前は、init のときに渡す：
#   terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform {
  backend "s3" {
    key          = "14-dr/backup.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
