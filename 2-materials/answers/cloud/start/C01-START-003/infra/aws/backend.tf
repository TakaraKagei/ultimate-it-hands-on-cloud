# 状態ファイル（state）を、S3 のバケットに置く。
# バケットの名前は、自分で作ったものに変える（terraform init -backend-config="bucket=..." でも渡せる）。
terraform {
  backend "s3" {
    bucket       = "uitho-tfstate-example"
    key          = "00-start/terraform.tfstate"
    region       = "ap-northeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
