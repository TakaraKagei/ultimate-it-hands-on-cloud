locals {
  tags = {
    project = "uitho-cloud"
    lesson  = "01-web"
  }
}

provider "aws" {
  region = "ap-northeast-1"
  default_tags {
    tags = local.tags
  }
}

# CloudFront のログの設定（CloudWatch のログ配信）は、us-east-1 で行う決まり
provider "aws" {
  alias  = "us_east_1"
  region = "us-east-1"
  default_tags {
    tags = local.tags
  }
}
