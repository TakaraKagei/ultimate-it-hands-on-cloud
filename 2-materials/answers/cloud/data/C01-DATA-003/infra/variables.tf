variable "name" {
  type    = string
  default = "uitho-sakura"
}

variable "suffix" {
  description = "バケットの名前を世界で1つにするための文字（例：openssl rand -hex 3）"
  type        = string
}

variable "bytes_scanned_cutoff" {
  description = "1回のクエリで読んでよい量の上限（バイト）。超えたクエリは取り消される。最小は10MB"
  type        = number
  default     = 1073741824 # 1GiB
}
