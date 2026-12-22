data "google_project" "this" {}

# プールの名前は、消してから30日は使い直せない。練習で作り直せるように、末尾を変える
resource "random_id" "suffix" {
  byte_length = 2
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "uitho-github-${random_id.suffix.hex}"
  display_name              = "GitHub Actions (uitho)"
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

# サイトのバケットのオブジェクトを、読む・置く・消す
resource "google_storage_bucket_iam_member" "deploy" {
  bucket = var.site_bucket
  role   = "roles/storage.objectUser"
  member = local.principal
}

# gcloud storage rsync は、最初にバケットの情報を読む（storage.buckets.get）。
# objectUser には入っていないので、このバケットだけに読み取りの役割を足す
resource "google_storage_bucket_iam_member" "deploy_bucket_read" {
  bucket = var.site_bucket
  role   = "roles/storage.legacyBucketReader"
  member = local.principal
}

# キャッシュの無効化に要る権限だけの、カスタムロール
# （定義済みの roles/compute.loadBalancerAdmin は、ロードバランサーを作り替えることまでできてしまう）
resource "google_project_iam_custom_role" "invalidator" {
  role_id     = "uithoCdnInvalidator${random_id.suffix.hex}"
  title       = "uitho CDN invalidator"
  permissions = ["compute.urlMaps.get", "compute.urlMaps.invalidateCache"]
}

resource "google_project_iam_member" "invalidate" {
  project = var.project_id
  role    = google_project_iam_custom_role.invalidator.id
  member  = local.principal
}
