resource "google_project_service" "asset" {
  service            = "cloudasset.googleapis.com"
  disable_on_destroy = false
}

# 知らせる先。教材では Pub/Sub のサブスクリプションから、手元で読む
resource "google_pubsub_topic" "findings" {
  name = "${var.name}-asset-findings"
}

resource "google_pubsub_subscription" "findings" {
  name                       = "${var.name}-asset-findings"
  topic                      = google_pubsub_topic.findings.id
  message_retention_duration = "86400s"
  ack_deadline_seconds       = 30
}

# Cloud Asset Inventory のサービスエージェント（初めて使うときに作られる）に、
# このトピックへ送る権限だけを付ける
resource "google_project_service_identity" "asset" {
  provider   = google-beta
  service    = "cloudasset.googleapis.com"
  depends_on = [google_project_service.asset]
}

resource "google_pubsub_topic_iam_member" "asset" {
  topic  = google_pubsub_topic.findings.id
  role   = "roles/pubsub.publisher"
  member = google_project_service_identity.asset.member
}

locals {
  basic_roles = join(", ", [for r in var.basic_roles : "\"${r}\""])

  feeds = {
    # SSH（22番）を、インターネットのどこからでも入れるファイアウォールのルール
    open-ssh = {
      content_type = "RESOURCE"
      asset_types  = ["compute.googleapis.com/Firewall"]
      expression   = <<-CEL
        !temporal_asset.deleted &&
        has(temporal_asset.asset.resource.data.sourceRanges) &&
        temporal_asset.asset.resource.data.sourceRanges.exists(r, r == "0.0.0.0/0") &&
        has(temporal_asset.asset.resource.data.allowed) &&
        temporal_asset.asset.resource.data.allowed.exists(a,
          a.IPProtocol == "all" ||
          (a.IPProtocol == "tcp" && (!has(a.ports) || a.ports.exists(p, p == "22"))))
      CEL
    }
    # プロジェクトで、前にはなかった人やサービスアカウントに、基本ロールが付いた
    basic-role-granted = {
      content_type = "IAM_POLICY"
      asset_types  = ["cloudresourcemanager.googleapis.com/Project"]
      expression   = <<-CEL
        temporal_asset.asset.iam_policy.bindings.exists(b,
          b.role in [${local.basic_roles}] &&
          b.members.exists(m,
            temporal_asset.prior_asset_state != google.cloud.asset.v1.TemporalAsset.PriorAssetState.PRESENT ||
            !temporal_asset.prior_asset.iam_policy.bindings.exists(p, p.role == b.role && m in p.members)))
      CEL
    }
    # バケットを、だれでも読めるようにした
    public-bucket = {
      content_type = "IAM_POLICY"
      asset_types  = ["storage.googleapis.com/Bucket"]
      expression   = <<-CEL
        temporal_asset.asset.iam_policy.bindings.exists(b,
          b.members.exists(m, m == "allUsers" || m == "allAuthenticatedUsers"))
      CEL
    }
  }
}

resource "google_cloud_asset_project_feed" "feed" {
  for_each        = local.feeds
  feed_id         = "${var.name}-${each.key}"
  billing_project = var.project_id
  content_type    = each.value.content_type
  asset_types     = each.value.asset_types

  feed_output_config {
    pubsub_destination {
      topic = google_pubsub_topic.findings.id
    }
  }

  condition {
    title      = each.key
    expression = trimspace(each.value.expression)
  }

  depends_on = [google_pubsub_topic_iam_member.asset]
}
