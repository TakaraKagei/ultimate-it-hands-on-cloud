variable "suffix" {
  description = "バケット名を世界で1つにするための文字（例：openssl rand -hex 3）"
  type        = string
}

variable "shard_count" {
  description = "シャードの数。36台 × 10秒に1件 ≒ 毎秒4件・3KB。1シャード（毎秒1,000件・1MB）で足りる"
  type        = number
  default     = 1
}
