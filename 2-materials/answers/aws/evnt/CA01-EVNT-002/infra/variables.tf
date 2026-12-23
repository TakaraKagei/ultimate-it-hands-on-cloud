variable "name" {
  type    = string
  default = "uitho-photo"
}

variable "suffix" {
  description = "バケットの名前を世界で1つにするための文字（例：openssl rand -hex 3）"
  type        = string
}

variable "lambda_timeout" {
  type    = number
  default = 60
}

variable "max_concurrency" {
  description = "このキューから同時に動く Lambda の数の上限（2〜1,000）。アカウントの空きより小さく"
  type        = number
  default     = 5
}

variable "upload_retention_days" {
  type    = number
  default = 7
}
