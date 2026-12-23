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
  description = "所有者の番号（gh api users/<名前> --jq .id）。名前は取り直せるが、番号は変わらない"
}

variable "github_repo_id" {
  type        = string
  description = "リポジトリの番号（gh api repos/<所有者>/<名前> --jq .id）"
}

variable "branch" {
  type    = string
  default = "main"
}

variable "site_bucket" {
  type        = string
  description = "03 で作ったサイトのバケット（terraform output site_bucket）"
}

variable "distribution_id" {
  type        = string
  description = "03 で作ったディストリビューションのID（terraform output distribution_id）"
}
