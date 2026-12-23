variable "name" {
  type    = string
  default = "uitho-checkin"
}

variable "vpc_cidr" {
  type    = string
  default = "10.30.0.0/16"
}

variable "azs" {
  type    = list(string)
  default = ["ap-northeast-1a", "ap-northeast-1c"]
}

variable "image_tag" {
  type        = string
  description = "ECR に置いたイメージのタグ（git のコミットなど）。latest は使わない"
  validation {
    condition     = var.image_tag != "latest" && length(var.image_tag) > 0
    error_message = "image_tag に latest は使えません。"
  }
}

variable "desired_count" {
  type    = number
  default = 2
  validation {
    condition     = var.desired_count >= 2
    error_message = "2つのゾーンに置くため、2以上にしてください。"
  }
}
