variable "project_id" {
  type = string
}

variable "github_owner_id" {
  type        = string
  description = "所有者の番号"
}

variable "github_repo_id" {
  type        = string
  description = "リポジトリの番号"
}

variable "branch" {
  type    = string
  default = "main"
}

variable "site_bucket" {
  type        = string
  description = "04 で作ったサイトのバケット"
}
