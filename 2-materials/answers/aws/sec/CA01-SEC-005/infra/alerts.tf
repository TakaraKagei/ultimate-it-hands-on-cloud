# 知らせる先。教材では SQS に入れて、手元で読む（メールなどは各自で SNS を足す）
resource "aws_sqs_queue" "alerts" {
  name                      = "${var.name}-detect-alerts"
  message_retention_seconds = 86400
}

resource "aws_sqs_queue_policy" "alerts" {
  queue_url = aws_sqs_queue.alerts.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "events.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = aws_sqs_queue.alerts.arn
      Condition = { ArnLike = { "aws:SourceArn" = "arn:aws:events:ap-northeast-1:${data.aws_caller_identity.me.account_id}:rule/${var.name}-*" } }
    }]
  })
}

locals {
  alert_rules = {
    # 重大度が High 以上の、GuardDuty の検出結果
    guardduty-high = {
      source        = ["aws.guardduty"]
      "detail-type" = ["GuardDuty Finding"]
      detail        = { severity = [{ numeric = [">=", var.alert_min_severity] }] }
    }
    # Config の決まりに合わなくなったとき
    config-noncompliant = {
      source        = ["aws.config"]
      "detail-type" = ["Config Rules Compliance Change"]
      detail        = { newEvaluationResult = { complianceType = ["NON_COMPLIANT"] }, configRuleName = [{ prefix = "${var.name}-" }] }
    }
  }
}

resource "aws_cloudwatch_event_rule" "alert" {
  for_each      = local.alert_rules
  name          = "${var.name}-${each.key}"
  event_pattern = jsonencode(each.value)
}

resource "aws_cloudwatch_event_target" "alert" {
  for_each = local.alert_rules
  rule     = aws_cloudwatch_event_rule.alert[each.key].name
  arn      = aws_sqs_queue.alerts.arn
}
