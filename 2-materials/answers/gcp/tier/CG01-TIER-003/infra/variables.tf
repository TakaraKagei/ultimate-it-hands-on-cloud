variable "project_id" {
  type = string
}

variable "region" {
  type    = string
  default = "asia-northeast1"
}

variable "name" {
  type    = string
  default = "uitho-maruyama"
}

variable "machine_type" {
  type    = string
  default = "e2-small"
}

variable "mig" {
  type = object({ min = number, max = number })
  default = {
    min = 2
    max = 4
  }
}

variable "db_tier" {
  type    = string
  default = "db-f1-micro"
}

variable "db_availability" {
  type        = string
  description = "REGIONAL（ゾーンをまたぐ予備あり）か ZONAL"
  default     = "REGIONAL"
}
