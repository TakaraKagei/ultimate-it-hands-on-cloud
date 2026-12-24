variable "project_id" {
  type = string
}

variable "name" {
  type    = string
  default = "uitho-aoba"
}

variable "photos_bucket" {
  description = "02 で作った、保険証の写真のバケット"
  type        = string
}

variable "key" {
  description = "02 で作った鍵（projects/…/cryptoKeys/…）"
  type        = string
}

variable "retention_days" {
  description = "記録を残す日数"
  type        = number
  default     = 400
}
