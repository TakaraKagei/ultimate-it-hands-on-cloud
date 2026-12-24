# 見張る仕組み：リクエストのログから数える指標・SLO・燃え方のアラート・稼働時間チェック・ダッシュボード
locals {
  # Cloud Run が残すリクエストのログ（API の入口で記録される。アプリまで届かなかった失敗も入る）
  request_log = join(" AND ", [
    "resource.type=\"cloud_run_revision\"",
    "resource.labels.service_name=\"${google_cloud_run_v2_service.api.name}\"",
    "logName=\"projects/${var.project_id}/logs/run.googleapis.com%2Frequests\"",
  ])
  checkout = "${local.request_log} AND httpRequest.requestMethod=\"POST\" AND httpRequest.requestUrl=~\"/checkout$\""
}

resource "google_logging_metric" "checkout_total" {
  name   = "uitho_kodama_checkout_total"
  filter = local.checkout
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

resource "google_logging_metric" "checkout_bad" {
  name   = "uitho_kodama_checkout_bad"
  filter = "${local.checkout} AND httpRequest.status>=500"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "INT64"
  }
}

# 商品の一覧の待ち時間（ミリ秒）の分布。リクエストのログの latency（例 "0.083s"）から取り出す
resource "google_logging_metric" "products_latency" {
  name            = "uitho_kodama_products_latency"
  filter          = "${local.request_log} AND httpRequest.requestMethod=\"GET\" AND httpRequest.requestUrl=~\"/products$\""
  value_extractor = "REGEXP_EXTRACT(httpRequest.latency, \"([0-9.]+)s\")"
  metric_descriptor {
    metric_kind = "DELTA"
    value_type  = "DISTRIBUTION"
    unit        = "s"
  }
  bucket_options {
    exponential_buckets {
      num_finite_buckets = 32
      growth_factor      = 1.4
      scale              = 0.01
    }
  }
}

resource "google_monitoring_custom_service" "shop" {
  service_id   = "uitho-kodama-ec"
  display_name = "こだまEC"
}

# 注文の可用性の SLO：よい件数 ÷ 全部の件数（ここでは、悪い件数と全部の件数で書く）
resource "google_monitoring_slo" "checkout" {
  service      = google_monitoring_custom_service.shop.service_id
  slo_id       = "checkout-availability"
  display_name = "注文の可用性 99.5%（28日）"
  goal         = var.slo_availability

  rolling_period_days = 28
  request_based_sli {
    good_total_ratio {
      bad_service_filter   = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.checkout_bad.name}\" resource.type=\"cloud_run_revision\""
      total_service_filter = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.checkout_total.name}\" resource.type=\"cloud_run_revision\""
    }
  }
}

# 燃え方のアラート：長い窓（1時間）と短い窓（5分）の両方が 14.4 倍を超えたら
resource "google_monitoring_alert_policy" "checkout_burn" {
  display_name = "uitho-kodama 注文の SLO が速く燃えている"
  combiner     = "AND"

  conditions {
    display_name = "燃え方 1時間"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.checkout.id}\", \"3600s\")"
      comparison      = "COMPARISON_GT"
      threshold_value = var.fast_burn_rate
      duration        = "0s"
    }
  }
  conditions {
    display_name = "燃え方 5分"
    condition_threshold {
      filter          = "select_slo_burn_rate(\"${google_monitoring_slo.checkout.id}\", \"300s\")"
      comparison      = "COMPARISON_GT"
      threshold_value = var.fast_burn_rate
      duration        = "0s"
    }
  }
  documentation {
    content   = "注文の失敗が、SLO の予算を速く使っています。ランブック：runbook.md の「注文の失敗」"
    mime_type = "text/markdown"
  }
  notification_channels = [google_monitoring_notification_channel.pubsub.id]
}

resource "google_monitoring_alert_policy" "products_latency" {
  display_name = "uitho-kodama 商品の一覧の p95 が遅い"
  combiner     = "OR"
  conditions {
    display_name = "p95 > ${var.latency_threshold_ms}ms（5分）"
    condition_threshold {
      filter          = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.products_latency.name}\" resource.type=\"cloud_run_revision\""
      comparison      = "COMPARISON_GT"
      threshold_value = var.latency_threshold_ms / 1000
      duration        = "0s"
      aggregations {
        alignment_period     = "300s"
        per_series_aligner   = "ALIGN_DELTA"
        cross_series_reducer = "REDUCE_PERCENTILE_95"
      }
    }
  }
  notification_channels = [google_monitoring_notification_channel.pubsub.id]
}

# 稼働時間チェック：外の何か所かから、1分ごとに /health を呼ぶ
resource "google_monitoring_uptime_check_config" "health" {
  display_name = "uitho-kodama health"
  timeout      = "10s"
  period       = "60s"
  http_check {
    path    = "/health" # Cloud Run では、z で終わるパス（/healthz など）は予約されていて、アプリに届かない
    port    = 443
    use_ssl = true
  }
  monitored_resource {
    type = "uptime_url"
    labels = {
      project_id = var.project_id
      host       = trimprefix(google_cloud_run_v2_service.api.uri, "https://")
    }
  }
}

resource "google_monitoring_dashboard" "main" {
  dashboard_json = jsonencode({
    displayName = "uitho-kodama"
    mosaicLayout = {
      columns = 12
      tiles = [
        {
          width = 6, height = 4
          widget = {
            title = "注文の件数と失敗（1分ごと）"
            xyChart = {
              dataSets = [
                for m in [google_logging_metric.checkout_total.name, google_logging_metric.checkout_bad.name] : {
                  timeSeriesQuery = {
                    timeSeriesFilter = {
                      filter      = "metric.type=\"logging.googleapis.com/user/${m}\" resource.type=\"cloud_run_revision\""
                      aggregation = { alignmentPeriod = "60s", perSeriesAligner = "ALIGN_DELTA", crossSeriesReducer = "REDUCE_SUM" }
                    }
                  }
                  plotType = "LINE"
                }
              ]
            }
          }
        },
        {
          xPos = 6, width = 6, height = 4
          widget = {
            title = "商品の一覧の p95（秒）"
            xyChart = {
              dataSets = [{
                timeSeriesQuery = {
                  timeSeriesFilter = {
                    filter      = "metric.type=\"logging.googleapis.com/user/${google_logging_metric.products_latency.name}\" resource.type=\"cloud_run_revision\""
                    aggregation = { alignmentPeriod = "60s", perSeriesAligner = "ALIGN_DELTA", crossSeriesReducer = "REDUCE_PERCENTILE_95" }
                  }
                }
                plotType = "LINE"
              }]
            }
          }
        },
        {
          yPos = 4, width = 12, height = 4
          widget = {
            title = "失敗のログ（版・クーポン・エラー）"
            logsPanel = {
              filter        = "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"${google_cloud_run_v2_service.api.name}\" AND severity>=ERROR AND jsonPayload.error:*"
              resourceNames = ["projects/${var.project_id}"]
            }
          }
        }
      ]
    }
  })
}
