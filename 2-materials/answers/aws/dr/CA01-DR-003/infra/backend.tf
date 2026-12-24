# バケットの名前は、init のときに渡す：
#   terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
# 本番では、状態ファイルも東京が使えないときに読める場所（大阪のバケットなど）に置く
terraform {
  backend "s3" {
    key          = "14-dr/drill.tfstate"
    region       = "ap-northeast-1"
    use_lockfile = true
  }
}
