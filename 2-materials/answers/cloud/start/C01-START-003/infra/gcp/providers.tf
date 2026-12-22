provider "google" {
  project = var.project_id
  region  = "asia-northeast1"

  # 作るものすべてに、同じ印を付ける（片付けと費用の集計に使う）
  default_labels = {
    project = "uitho-cloud"
    lesson  = "00-start"
  }
}

variable "project_id" {
  type        = string
  description = "練習用のプロジェクトのID（terraform.tfvars か、環境変数 TF_VAR_project_id で渡す）"
}
