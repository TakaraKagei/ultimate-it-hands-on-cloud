variable "name" {
  description = "作るものの名前の頭"
  type        = string
  default     = "uitho-aoba"
}

variable "deletion_window_days" {
  description = "鍵の削除を予約してから、本当に消えるまでの日数（7〜30）。教材では最短の7日"
  type        = number
  default     = 7
}

variable "rotation_days" {
  description = "秘密の値を自動で変える間隔"
  type        = number
  default     = 30
}
