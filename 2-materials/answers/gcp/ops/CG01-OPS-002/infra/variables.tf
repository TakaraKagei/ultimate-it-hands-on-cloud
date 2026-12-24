variable "project_id" {
  type = string
}

variable "image" {
  description = "API のイメージ（setup.sh が Cloud Build で作る）"
  type        = string
}

variable "slo_availability" {
  type    = number
  default = 0.995
}

variable "fast_burn_rate" {
  type    = number
  default = 14.4
}

variable "latency_threshold_ms" {
  type    = number
  default = 800
}
