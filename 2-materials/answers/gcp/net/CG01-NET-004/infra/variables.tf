variable "project_id" {
  type = string
}

variable "name" {
  type    = string
  default = "uitho-yama"
}

variable "zone" {
  description = "社内だけの名前"
  type        = string
  default     = "yamabiko.internal"
}

variable "shadow_zone" {
  description = "公開されている名前と同じ名前の、限定公開ゾーン（隠れてしまう例。空なら作らない）"
  type        = string
  default     = "example.com"
}
