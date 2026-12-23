# 状態ファイル（state）を、Cloud Storage のバケットに置く。
# バケットの名前は、自分で作ったものに変える。
terraform {
  backend "gcs" {
    bucket = "uitho-tfstate-example"
    prefix = "00-start"
  }
}
