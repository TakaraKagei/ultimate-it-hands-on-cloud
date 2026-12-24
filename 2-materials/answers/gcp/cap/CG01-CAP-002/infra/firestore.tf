# このシステム専用の、名前付きのデータベース
resource "google_firestore_database" "main" {
  name        = var.name
  location_id = var.region
  type        = "FIRESTORE_NATIVE"

  # 前の日の状態まで戻せるように（RFP：RPO 1日）。7日までの時点に戻せる
  point_in_time_recovery_enablement = "POINT_IN_TIME_RECOVERY_ENABLED"

  # この教材では、確かめたら消す。本番では DELETE_PROTECTION_ENABLED にする
  delete_protection_state = "DELETE_PROTECTION_DISABLED"
  deletion_policy         = "DELETE"

  depends_on = [google_project_service.api]
}
