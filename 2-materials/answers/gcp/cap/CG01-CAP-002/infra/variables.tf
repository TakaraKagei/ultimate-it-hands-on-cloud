variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "asia-northeast1"
}

variable "name" {
  type    = string
  default = "uitho-aoba"
}

variable "max_instances" {
  description = "関数の最大の台数（いたずらで費用が増えないように）"
  type        = number
  default     = 10
}

variable "log_retention_days" {
  description = "アクセスの記録を残す日数（RFP：1年）"
  type        = number
  default     = 365
}
