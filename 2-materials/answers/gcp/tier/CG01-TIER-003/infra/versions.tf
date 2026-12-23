terraform {
  required_version = ">= 1.11" # 書き込み専用の属性（*_wo）と ephemeral を使う
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 8.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
  }
}
