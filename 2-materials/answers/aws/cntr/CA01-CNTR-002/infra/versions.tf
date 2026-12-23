terraform {
  required_version = ">= 1.11" # 書き込み専用の属性（*_wo）と ephemeral を使う
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
  }
}
