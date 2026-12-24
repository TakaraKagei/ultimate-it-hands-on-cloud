# 見張る仕組み：SLO の燃え方のアラーム・遅さのアラーム・ダッシュボード
locals {
  api_dims = {
    ApiId = aws_apigatewayv2_api.api.id
    Stage = "$default"
  }
  # 燃え方 14.4 倍のときの、失敗の割合（14.4 × 0.5% = 7.2%）
  fast_threshold = var.fast_burn_rate * (1 - var.slo_availability)
  windows        = { short = 300, long = 3600 } # 短い窓 5 分・長い窓 1 時間
}

resource "aws_sns_topic" "alerts" {
  name = "uitho-kodama-alerts" # 通知先（メールなど）は、自分で購読を足す
}

# 注文の失敗の割合（5xx ÷ 件数）が、窓の間に燃え方 14.4 倍を超えたか
resource "aws_cloudwatch_metric_alarm" "checkout_burn" {
  for_each            = local.windows
  alarm_name          = "uitho-kodama-checkout-burn-${each.key}"
  alarm_description   = "注文の失敗の割合が、${each.value / 60}分の窓で燃え方${var.fast_burn_rate}倍を超えた"
  comparison_operator = "GreaterThanThreshold"
  threshold           = local.fast_threshold
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"

  metric_query {
    id          = "ratio"
    expression  = "IF(requests > 0, errors / requests, 0)"
    label       = "checkout error ratio"
    return_data = true
  }
  metric_query {
    id = "errors"
    metric {
      namespace   = "AWS/ApiGateway"
      metric_name = "5xx"
      dimensions  = merge(local.api_dims, { Method = "POST", Resource = "/checkout" })
      period      = each.value
      stat        = "Sum"
    }
  }
  metric_query {
    id = "requests"
    metric {
      namespace   = "AWS/ApiGateway"
      metric_name = "Count"
      dimensions  = merge(local.api_dims, { Method = "POST", Resource = "/checkout" })
      period      = each.value
      stat        = "Sum"
    }
  }
}

# 短い窓と長い窓の両方が超えたときだけ、人を起こす（すぐ戻る小さな失敗では起こさない）
resource "aws_cloudwatch_composite_alarm" "checkout_page" {
  alarm_name        = "uitho-kodama-checkout-page"
  alarm_description = "注文の SLO が速く燃えている。ランブック：runbook.md の「注文の失敗」"
  alarm_rule        = "ALARM(\"${aws_cloudwatch_metric_alarm.checkout_burn["short"].alarm_name}\") AND ALARM(\"${aws_cloudwatch_metric_alarm.checkout_burn["long"].alarm_name}\")"
  alarm_actions     = [aws_sns_topic.alerts.arn]
  ok_actions        = [aws_sns_topic.alerts.arn]
}

# 商品の一覧の p95 が目安を超えた（起こさず、チケットにする強さ）
resource "aws_cloudwatch_metric_alarm" "products_latency" {
  alarm_name          = "uitho-kodama-products-p95"
  alarm_description   = "商品の一覧の p95 が ${var.latency_threshold_ms}ms を超えた"
  namespace           = "AWS/ApiGateway"
  metric_name         = "Latency"
  dimensions          = merge(local.api_dims, { Method = "GET", Resource = "/products" })
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = var.latency_threshold_ms
  treat_missing_data  = "notBreaching"
}

resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = "uitho-kodama"
  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric", x = 0, y = 0, width = 12, height = 6
        properties = {
          title = "注文の件数と失敗（5xx）", region = "ap-northeast-1", stat = "Sum", period = 60
          metrics = [
            ["AWS/ApiGateway", "Count", "ApiId", aws_apigatewayv2_api.api.id, "Stage", "$default", "Method", "POST", "Resource", "/checkout"],
            [".", "5xx", ".", ".", ".", ".", ".", ".", ".", "."]
          ]
        }
      },
      {
        type = "metric", x = 12, y = 0, width = 12, height = 6
        properties = {
          title = "p95 の待ち時間（ms）", region = "ap-northeast-1", stat = "p95", period = 60
          metrics = [
            ["AWS/ApiGateway", "Latency", "ApiId", aws_apigatewayv2_api.api.id, "Stage", "$default", "Method", "POST", "Resource", "/checkout"],
            ["...", "GET", ".", "/products"]
          ]
          annotations = { horizontal = [{ value = var.latency_threshold_ms, label = "目安" }] }
        }
      },
      {
        type = "alarm", x = 0, y = 6, width = 12, height = 3
        properties = {
          title  = "アラーム"
          alarms = concat([aws_cloudwatch_composite_alarm.checkout_page.arn, aws_cloudwatch_metric_alarm.products_latency.arn], [for a in aws_cloudwatch_metric_alarm.checkout_burn : a.arn])
        }
      },
      {
        type = "log", x = 12, y = 6, width = 12, height = 6
        properties = {
          title = "失敗の内訳（版・クーポン・エラー）", region = "ap-northeast-1"
          query = "SOURCE '${aws_cloudwatch_log_group.api.name}' | filter level = 'ERROR' | stats count(*) as n by release, coupon, error | sort n desc"
          view  = "table"
        }
      }
    ]
  })
}

output "dashboard" {
  value = aws_cloudwatch_dashboard.main.dashboard_name
}
