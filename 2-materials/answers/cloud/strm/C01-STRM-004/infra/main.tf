# 異常を見つけて知らせる：Kinesis → Lambda（重複は DynamoDB で1回に）→ EMF の指標 → アラーム → SNS
variable "alarm_email" {
  description = "知らせるメールアドレス（空なら購読を作らない）"
  type        = string
  default     = ""
}

locals {
  name   = "uitho-hinata-detector"
  stream = "uitho-hinata-readings" # 03で作ったストリーム
}

data "aws_kinesis_stream" "readings" {
  name = local.stream
}

# ---- 重複を見分ける表（1日で自動で消える） ----
resource "aws_dynamodb_table" "seen" {
  name         = "uitho-hinata-seen"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "k"
  attribute {
    name = "k"
    type = "S"
  }
  ttl {
    attribute_name = "expires"
    enabled        = true
  }
}

# ---- 読み切れなかった値の行き先 ----
resource "aws_sqs_queue" "failed" {
  name                      = "${local.name}-failed"
  message_retention_seconds = 1209600 # 14日
  sqs_managed_sse_enabled   = true
}

# ---- Lambda ----
data "archive_file" "detector" {
  type        = "zip"
  output_path = "${path.module}/build/detector.zip"
  source {
    content  = file("${path.module}/../detector/rules.py")
    filename = "rules.py"
  }
  source {
    content  = file("${path.module}/../detector/aws_handler.py")
    filename = "aws_handler.py"
  }
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "detector" {
  name               = local.name
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

data "aws_iam_policy_document" "detector" {
  statement {
    sid       = "ReadStream"
    actions   = ["kinesis:DescribeStream", "kinesis:DescribeStreamSummary", "kinesis:GetRecords", "kinesis:GetShardIterator", "kinesis:ListShards", "kinesis:ListStreams", "kinesis:SubscribeToShard"]
    resources = [data.aws_kinesis_stream.readings.arn]
  }
  statement {
    sid       = "Decrypt" # ストリームは AWS 管理のキーで暗号化してある
    actions   = ["kms:Decrypt"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "kms:ViaService"
      values   = ["kinesis.ap-northeast-1.amazonaws.com"]
    }
  }
  statement {
    sid       = "Seen"
    actions   = ["dynamodb:PutItem"]
    resources = [aws_dynamodb_table.seen.arn]
  }
  statement {
    sid       = "OnFailure"
    actions   = ["sqs:SendMessage"]
    resources = [aws_sqs_queue.failed.arn]
  }
  statement {
    sid       = "Logs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.detector.arn}:*"]
  }
}

resource "aws_iam_role_policy" "detector" {
  role   = aws_iam_role.detector.id
  policy = data.aws_iam_policy_document.detector.json
}

resource "aws_cloudwatch_log_group" "detector" {
  name              = "/aws/lambda/${local.name}"
  retention_in_days = 14
}

resource "aws_lambda_function" "detector" {
  function_name    = local.name
  role             = aws_iam_role.detector.arn
  runtime          = "python3.13"
  handler          = "aws_handler.handler"
  filename         = data.archive_file.detector.output_path
  source_code_hash = data.archive_file.detector.output_base64sha256
  timeout          = 30
  memory_size      = 256
  environment {
    variables = { SEEN_TABLE = aws_dynamodb_table.seen.name }
  }
  depends_on = [aws_cloudwatch_log_group.detector, aws_iam_role_policy.detector]
}

resource "aws_lambda_event_source_mapping" "readings" {
  event_source_arn                   = data.aws_kinesis_stream.readings.arn
  function_name                      = aws_lambda_function.detector.arn
  starting_position                  = "LATEST"
  batch_size                         = 100
  maximum_batching_window_in_seconds = 5    # 5秒ぶん溜めてから呼ぶ（呼ぶ回数を減らす）
  parallelization_factor             = 1    # 同じ機械の順番を保つ
  bisect_batch_on_function_error     = true # 失敗したら半分に分けて、原因の値を探す
  maximum_retry_attempts             = 3    # 既定の -1（ずっと）だと、1件の失敗でシャードが止まり続ける
  maximum_record_age_in_seconds      = 3600 # 1時間より古い値は、もう知らせても遅い
  function_response_types            = ["ReportBatchItemFailures"]
  destination_config {
    on_failure {
      destination_arn = aws_sqs_queue.failed.arn
    }
  }
}

# ---- 知らせる ----
resource "aws_sns_topic" "alerts" {
  name = "uitho-hinata-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  count     = var.alarm_email == "" ? 0 : 1
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alarm_email
}

# 暑い：1分に3件以上を、3分のうち2回（1回だけのはずれ値では鳴らさない）
resource "aws_cloudwatch_metric_alarm" "hot" {
  alarm_name          = "uitho-hinata-hot"
  alarm_description   = "どこかの棟で、35℃以上が続いている。ログの msg=hot で棟と機械を確かめる"
  namespace           = "uitho/hinata"
  metric_name         = "HotReadings"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 3
  datapoints_to_alarm = 2
  threshold           = 3
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching" # 暑い値がない＝ふつう
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}

# 全部止まった：1分に届いた件数が10件より少ない状態が、3分続く（36台なら1分に約216件届く）
# 何も届かないと、指標の点そのものがない。FILL で「ない」を0にして、すぐ判定させる
# （点がないまま treat_missing_data = "breaching" に任せると、止まってから鳴るまで15分かかった）
resource "aws_cloudwatch_metric_alarm" "silent" {
  alarm_name          = "uitho-hinata-silent"
  alarm_description   = "センサーの値がほとんど届いていない。農園の通信の親機を確かめる"
  evaluation_periods  = 3
  datapoints_to_alarm = 3
  threshold           = 10
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]

  metric_query {
    id = "incoming"
    metric {
      namespace   = "AWS/Kinesis"
      metric_name = "IncomingRecords"
      dimensions  = { StreamName = local.stream }
      stat        = "Sum"
      period      = 60
    }
  }
  metric_query {
    id          = "filled"
    expression  = "FILL(incoming, 0)"
    label       = "届いた件数（ないときは0）"
    return_data = true
  }
}

# 読み切れなかった値がある
resource "aws_cloudwatch_metric_alarm" "failed" {
  alarm_name          = "uitho-hinata-detector-failed"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = aws_sqs_queue.failed.name }
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}
