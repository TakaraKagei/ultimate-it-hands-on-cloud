# 秘密の値を変える時期になったら、Pub/Sub に知らせが届く
resource "google_pubsub_topic" "rotate" {
  name = "${var.name}-secret-rotate"
}

resource "google_pubsub_topic_iam_member" "sm" {
  topic  = google_pubsub_topic.rotate.id
  role   = "roles/pubsub.publisher"
  member = google_project_service_identity.secretmanager.member
}

resource "google_pubsub_subscription" "rotate" {
  name                       = "${var.name}-secret-rotate"
  topic                      = google_pubsub_topic.rotate.id
  message_retention_duration = "3600s"
}

resource "google_secret_manager_secret" "sms" {
  secret_id = "${var.name}-sms-api-key"
  replication {
    user_managed {
      replicas {
        location = "asia-northeast1"
        customer_managed_encryption {
          kms_key_name = google_kms_crypto_key.data.id
        }
      }
    }
  }
  topics {
    name = google_pubsub_topic.rotate.id
  }
  rotation {
    rotation_period    = var.secret_rotation
    next_rotation_time = timeadd(plantimestamp(), "600s")
  }
  lifecycle {
    ignore_changes = [rotation[0].next_rotation_time]
  }
  depends_on = [google_kms_crypto_key_iam_member.users, google_pubsub_topic_iam_member.sm]
}

resource "google_secret_manager_secret_version" "first" {
  secret      = google_secret_manager_secret.sms.id
  secret_data = jsonencode({ api_key = "sk-initial" })
  lifecycle {
    ignore_changes = [secret_data]
  }
}

resource "google_secret_manager_secret_iam_member" "app" {
  secret_id = google_secret_manager_secret.sms.id
  role      = "roles/secretmanager.secretAccessor"
  member    = google_service_account.app.member
}
