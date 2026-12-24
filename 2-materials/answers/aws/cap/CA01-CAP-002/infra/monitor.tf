# 知らせる先。メールの購読は、運用する人が自分のアドレスで足す（コードには書かない）
resource "aws_sns_topic" "alarm" {
  name = "${var.name}-alarm"
}

locals {
  api_dims = { ApiId = aws_apigatewayv2_api.http.id, Stage = "$default" }
  fn_dims  = { FunctionName = aws_lambda_function.app.function_name }
}

# サーバーの誤り（5xx）が、5分で5回以上
resource "aws_cloudwatch_metric_alarm" "api_5xx" {
  alarm_name          = "${var.name}-api-5xx"
  namespace           = "AWS/ApiGateway"
  metric_name         = "5xx"
  dimensions          = local.api_dims
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 5
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarm.arn]
  ok_actions          = [aws_sns_topic.alarm.arn]
}

# 95% の応答が1秒を超えた状態が、5分ずつ3回続いた（RFP：95% が1秒以内）
resource "aws_cloudwatch_metric_alarm" "api_p95" {
  alarm_name          = "${var.name}-api-p95"
  namespace           = "AWS/ApiGateway"
  metric_name         = "Latency"
  dimensions          = local.api_dims
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 3
  threshold           = 1000
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarm.arn]
}

# 関数の誤り
resource "aws_cloudwatch_metric_alarm" "fn_errors" {
  alarm_name          = "${var.name}-fn-errors"
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = local.fn_dims
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarm.arn]
}

# 同時実行の上限で断られた（Throttles）
resource "aws_cloudwatch_metric_alarm" "fn_throttles" {
  alarm_name          = "${var.name}-fn-throttles"
  namespace           = "AWS/Lambda"
  metric_name         = "Throttles"
  dimensions          = local.fn_dims
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarm.arn]
}
