variable "name" {
  type    = string
  default = "uitho-yama"
}

variable "gcp_project_id" {
  type = string
}

# 2つのクラウドの範囲は、重ならないように 01 の計画から取る
variable "aws_cidr" {
  description = "AWS の VPC（01 の計画で、次に空いていた範囲）"
  type        = string
  default     = "10.21.0.0/16"
}

variable "gcp_cidr" {
  description = "Google Cloud のサブネット（01 で決めた本番の範囲）"
  type        = string
  default     = "10.16.0.0/22"
}

variable "aws_asn" {
  description = "AWS 側（仮想プライベートゲートウェイ）の BGP の番号"
  type        = number
  default     = 64512
}

variable "gcp_asn" {
  description = "Google Cloud 側（Cloud Router）の BGP の番号"
  type        = number
  default     = 65010
}
