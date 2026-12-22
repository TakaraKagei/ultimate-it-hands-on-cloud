variable "name" {
  type        = string
  description = "名前の頭（バケット名に使う。世界で1つになるよう、末尾に英数字を足す）"
  default     = "uitho-minato"
}

variable "html_ttl" {
  type        = number
  description = "HTML のキャッシュの秒数（R4：5分以内に届く）"
  default     = 60

  validation {
    condition     = var.html_ttl >= 0 && var.html_ttl <= 300
    error_message = "R4（更新から5分以内）を守るため、0〜300秒にしてください。"
  }
}

variable "log_retention_days" {
  type        = number
  description = "アクセスの記録を残す日数（R8）"
  default     = 90
}
