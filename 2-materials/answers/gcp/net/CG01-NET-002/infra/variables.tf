variable "project_id" {
  type = string
}

variable "name" {
  type    = string
  default = "uitho-yama"
}

variable "private_google_access" {
  description = "サブネットで、限定公開の Google アクセスを有効にするか（無料）"
  type        = bool
  default     = true
}
