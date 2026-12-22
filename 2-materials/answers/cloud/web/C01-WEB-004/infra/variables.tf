variable "project_id" {
  type        = string
  description = "練習用のプロジェクトのID（環境変数 TF_VAR_project_id で渡す）"
}

variable "name" {
  type    = string
  default = "uitho-minato"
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
  type    = number
  default = 90
}
