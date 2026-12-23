output "workload_identity_provider" {
  description = "GitHub のリポジトリ変数 GCP_WIF_PROVIDER に入れる"
  value       = google_iam_workload_identity_pool_provider.github.name
}
