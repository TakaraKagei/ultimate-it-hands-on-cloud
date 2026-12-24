variable "suffix" {
  description = "バケットの名前に付ける、自分で決めた6文字（英小文字と数字）"
  type        = string
}

variable "kubernetes_version" {
  type    = string
  default = "1.37"
}
