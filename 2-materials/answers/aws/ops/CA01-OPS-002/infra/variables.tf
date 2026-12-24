variable "slo_availability" {
  description = "注文（POST /checkout）の可用性の SLO"
  type        = number
  default     = 0.995
}

variable "fast_burn_rate" {
  description = "すぐに起こす燃え方（1時間で、28日分の予算の約2%を使う速さ）"
  type        = number
  default     = 14.4
}

variable "latency_threshold_ms" {
  description = "商品の一覧（GET /products）の p95 の目安"
  type        = number
  default     = 800
}

variable "release" {
  type    = string
  default = "2027.07.1"
}

variable "fault_rate" {
  description = "演習用：決済が失敗する割合"
  type        = number
  default     = 0
}

variable "slow_ms" {
  description = "演習用：決済に足す待ち時間"
  type        = number
  default     = 0
}
