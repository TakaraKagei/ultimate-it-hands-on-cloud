variable "id" {
  description = "テナントの id（例：himawari）"
  type        = string
}

variable "suffix" {
  type = string
}

variable "cluster_name" {
  type = string
}

variable "shifts_file" {
  description = "最初に入れておくシフトのファイル"
  type        = string
}
