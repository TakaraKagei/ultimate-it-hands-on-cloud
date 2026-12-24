# 知らせる先。教材では SQS に入れて、手元で読む（メールなどは各自で SNS を足す）
resource "aws_sqs_queue" "alerts" {
  name                      = "${var.name}-security-alerts"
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
  # すぐに知らせる操作。このシステムのリソースに対するものだけ
  rules = {
    key-danger = {
      source = ["aws.kms"]
      detail = {
        eventName         = ["DisableKey", "ScheduleKeyDeletion", "PutKeyPolicy"]
        requestParameters = { keyId = [var.key_arn, element(split("/", var.key_arn), 1)] }
      }
    }
    bucket-exposed = {
      source = ["aws.s3"]
      detail = {
        eventName         = ["PutBucketPolicy", "DeleteBucketPolicy", "PutBucketAcl", "DeletePublicAccessBlock", "PutPublicAccessBlock"]
        requestParameters = { bucketName = [var.photos_bucket] }
      }
    }
  }
}

resource "aws_cloudwatch_event_rule" "detect" {
  for_each = local.rules
  name     = "${var.name}-${each.key}"
  event_pattern = jsonencode({
    source        = each.value.source
    "detail-type" = ["AWS API Call via CloudTrail"]
    detail        = each.value.detail
  })
}

resource "aws_cloudwatch_event_target" "detect" {
  for_each = local.rules
  rule     = aws_cloudwatch_event_rule.detect[each.key].name
  arn      = aws_sqs_queue.alerts.arn
}

# 外から使えるリソースを見つける（IAM Access Analyzer の外部アクセスの分析。無料）
resource "aws_accessanalyzer_analyzer" "this" {
  analyzer_name = "${var.name}-analyzer"
  type          = "ACCOUNT"
}

output "trail_bucket" { value = aws_s3_bucket.trail.id }
output "alerts_queue" { value = aws_sqs_queue.alerts.id }
