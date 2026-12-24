# 訓練の場所は大阪。東京が使えない前提なので、東京のリソースは参照しない
provider "aws" {
  region = "ap-northeast-3"
  default_tags {
    tags = {
      project = "uitho-cloud"
      lesson  = "14-dr"
    }
  }
}
