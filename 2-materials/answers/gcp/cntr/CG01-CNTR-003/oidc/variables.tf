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

variable "name" {
  type        = string
  description = "02 で作ったもの（Artifact Registry・Cloud Run）の名前"
  default     = "uitho-checkin"
}
