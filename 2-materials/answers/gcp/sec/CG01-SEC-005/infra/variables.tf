variable "project_id" {
  type = string
}

variable "name" {
  type    = string
  default = "uitho-aoba"
}

variable "basic_roles" {
  description = "強すぎるので、だれにも新しく付けない基本ロール"
  type        = list(string)
  default     = ["roles/owner", "roles/editor", "roles/viewer"]
}
