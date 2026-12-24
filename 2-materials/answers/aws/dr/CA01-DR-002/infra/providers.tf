provider "aws" {
  region = "ap-northeast-1"
  default_tags {
    tags = {
      project = "uitho-cloud"
      lesson  = "14-dr"
    }
  }
}

# 災害のときに使う、大阪リージョン
provider "aws" {
  alias  = "osaka"
  region = "ap-northeast-3"
  default_tags {
    tags = {
      project = "uitho-cloud"
      lesson  = "14-dr"
    }
  }
}
