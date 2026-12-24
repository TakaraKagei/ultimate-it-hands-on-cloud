variable "name" {
  type    = string
  default = "uitho-iroha"
}

variable "my_ip" {
  description = "DB につなぐ手元の PC の IP アドレス（例：203.0.113.10）。curl -s https://checkip.amazonaws.com で調べる"
  type        = string
}

variable "lock_min_days" {
  description = "大阪のボールトで、復旧ポイントを消せない最短の日数（ボールトロック）"
  type        = number
  default     = 1
}

variable "receipts_lock_days" {
  description = "証憑のバケットで、新しいバージョンを消せない日数（練習なのでガバナンスモードで1日）"
  type        = number
  default     = 1
}
