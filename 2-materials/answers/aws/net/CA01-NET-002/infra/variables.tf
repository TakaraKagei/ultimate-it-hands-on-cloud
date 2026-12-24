variable "name" {
  type    = string
  default = "uitho-yama"
}

variable "enable_s3_endpoint" {
  description = "S3 のゲートウェイ型エンドポイントを作るか（無料）"
  type        = bool
  default     = true
}

variable "enable_sts_endpoint" {
  description = "STS のインターフェース型エンドポイントを作るか（1時間 $0.014）"
  type        = bool
  default     = true
}
