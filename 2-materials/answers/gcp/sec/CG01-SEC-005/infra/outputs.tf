output "subscription" {
  value = google_pubsub_subscription.findings.id
}

output "feeds" {
  value = [for f in google_cloud_asset_project_feed.feed : f.feed_id]
}
