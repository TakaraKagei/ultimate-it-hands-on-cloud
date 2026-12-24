variable "name" {
  type    = string
  default = "uitho-aoba"
}

variable "throttle_rate" {
  description = "API 全体の、1秒あたりのリクエストの上限（いたずらで費用が増えないように）"
  type        = number
  default     = 50
}

variable "throttle_burst" {
  type    = number
  default = 100
}

variable "log_retention_days" {
  description = "アクセスの記録を残す日数（RFP：1年）"
  type        = number
  default     = 365
}
