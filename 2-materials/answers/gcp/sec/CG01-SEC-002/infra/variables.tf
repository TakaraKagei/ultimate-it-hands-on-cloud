variable "project_id" {
  type = string
}

variable "name" {
  description = "作るものの名前の頭"
  type        = string
  default     = "uitho-aoba"
}

variable "key_rotation" {
  description = "鍵の新しい版を自動で作る間隔"
  type        = string
  default     = "7776000s" # 90日
}

variable "destroy_after" {
  description = "鍵の版の破棄を予約してから、本当に消えるまで。教材では最短の1日"
  type        = string
  default     = "86400s"
}

variable "secret_rotation" {
  description = "秘密の値を変える時期を知らせる間隔"
  type        = string
  default     = "2592000s" # 30日
}
