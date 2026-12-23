# プールの名前は、消してから30日は使い直せない。練習で作り直せるように、末尾を変える
resource "random_id" "suffix" {
  byte_length = 2
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "uitho-gh-${random_id.suffix.hex}"
  display_name              = "GitHub Actions (checkin)"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"
  display_name                       = "GitHub OIDC"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }

  attribute_mapping = {
    "google.subject"                = "assertion.sub"
    "attribute.repository_id"       = "assertion.repository_id"
    "attribute.repository_owner_id" = "assertion.repository_owner_id"
    "attribute.ref"                 = "assertion.ref"
  }

  # プールに入れるのは、このリポジトリの main ブランチだけ（名前ではなく番号で）
  attribute_condition = "assertion.repository_owner_id == '${var.github_owner_id}' && assertion.repository_id == '${var.github_repo_id}' && assertion.ref == 'refs/heads/${var.branch}'"
}

locals {
  principal = "principalSet://iam.googleapis.com/${google_iam_workload_identity_pool.github.name}/attribute.repository_id/${var.github_repo_id}"
}

# このリポジトリにだけ、イメージを置ける
resource "google_artifact_registry_repository_iam_member" "push" {
  location   = "asia-northeast1"
  repository = var.name
  role       = "roles/artifactregistry.writer"
  member     = local.principal
}

# このサービスにだけ、新しいリビジョンを出し、トラフィックを切り替えられる
resource "google_cloud_run_v2_service_iam_member" "deploy" {
  location = "asia-northeast1"
  name     = var.name
  role     = "roles/run.developer"
  member   = local.principal
}

# リビジョンを「Cloud Run 専用のサービスアカウント」で動かすために、そのアカウントだけを使える
resource "google_service_account_iam_member" "act_as" {
  service_account_id = "projects/${var.project_id}/serviceAccounts/${var.name}-run@${var.project_id}.iam.gserviceaccount.com"
  role               = "roles/iam.serviceAccountUser"
  member             = local.principal
}
