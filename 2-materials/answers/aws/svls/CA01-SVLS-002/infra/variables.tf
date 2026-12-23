variable "name" {
  type    = string
  default = "uitho-entry"
}

variable "race_id" {
  type    = string
  default = "2027"
}

variable "race_date" {
  type    = string
  default = "2027-03-14"
}

variable "capacity" {
  type        = map(number)
  description = "種目ごとの定員"
  default     = { half = 2000, "10k" = 1000 }
}

variable "throttle_rate" {
  type        = number
  description = "API 全体の、1秒あたりのリクエストの上限（定常）"
  default     = 500
}

variable "throttle_burst" {
  type    = number
  default = 1000
}

variable "reserved_concurrency" {
  type        = number
  description = "Lambda の同時実行の予約。-1 は予約なし（予約できるのは、予約されていない分 − 100 まで）"
  default     = -1
}

variable "allow_admin_auth" {
  type        = bool
  description = "動作確認で、AWS CLI からトークンを取るときだけ true"
  default     = false
}
