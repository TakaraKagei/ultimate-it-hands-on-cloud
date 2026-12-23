variable "github_owner" {
  type        = string
  description = "GitHub のユーザー名（または組織名）"
}

variable "github_repo" {
  type        = string
  description = "リポジトリ名（所有者を含めない）"
}

variable "github_owner_id" {
  type        = string
  description = "所有者の番号（gh api users/<名前> --jq .id）"
}

variable "github_repo_id" {
  type        = string
  description = "リポジトリの番号（gh api repos/<所有者>/<名前> --jq .id）"
}

variable "branch" {
  type    = string
  default = "main"
}

variable "name" {
  type        = string
  description = "03 で作ったもの（ECR・クラスター・サービス・ロール）の名前"
  default     = "uitho-checkin"
}
