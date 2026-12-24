variable "project_id" {
  type = string
}

variable "name" {
  type    = string
  default = "uitho-iroha"
}

variable "my_ip" {
  description = "DB につなぐ手元の PC の IP アドレス（例：203.0.113.10）"
  type        = string
}

variable "retention_seconds" {
  description = "バケットの保持ポリシー（練習なので1日。本番の証憑は10年で、ロックする）"
  type        = number
  default     = 86400
}
