# 毎朝の集計（EventBridge Scheduler → Lambda → Athena）。03のレッスンのデータレイクを使う
variable "suffix" {
  description = "03で使った SUFFIX"
  type        = string
}

variable "alarm_email" {
  description = "失敗を知らせるメールアドレス（空なら購読を作らない）"
  type        = string
  default     = ""
}

locals {
  name      = "uitho-sakura-daily"
  bucket    = "uitho-sakura-lake-${var.suffix}"
  database  = "uitho_sakura"
  workgroup = "uitho-sakura-etl"
}

data "aws_caller_identity" "me" {}
data "aws_region" "here" {}

data "archive_file" "job" {
  type        = "zip"
  output_path = "${path.module}/build/job.zip"
  source {
    content  = file("${path.module}/../job/checks.py")
    filename = "checks.py"
  }
  source {
    content  = file("${path.module}/../job/engines.py")
    filename = "engines.py"
  }
  source {
    content  = file("${path.module}/../job/main.py")
    filename = "main.py"
  }
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "job" {
  name               = local.name
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_cloudwatch_log_group" "job" {
  name              = "/aws/lambda/${local.name}"
  retention_in_days = 30
}

locals {
  arn_prefix = "${data.aws_region.here.region}:${data.aws_caller_identity.me.account_id}"
}

# Athena でクエリを流すには、Athena・Glue（表の定義）・S3（データと結果）の3つの権限が要る
data "aws_iam_policy_document" "job" {
  statement {
    sid       = "Athena"
    actions   = ["athena:StartQueryExecution", "athena:GetQueryExecution", "athena:GetQueryResults"]
    resources = ["arn:aws:athena:${local.arn_prefix}:workgroup/${local.workgroup}"]
  }
  statement {
    sid = "GlueCatalog"
    actions = ["glue:GetDatabase", "glue:GetTable", "glue:GetTables", "glue:GetPartitions",
    "glue:BatchGetPartition", "glue:UpdateTable"] # Iceberg の書き込みは、表の定義（メタデータの場所）を更新する
    resources = [
      "arn:aws:glue:${local.arn_prefix}:catalog",
      "arn:aws:glue:${local.arn_prefix}:database/${local.database}",
      "arn:aws:glue:${local.arn_prefix}:table/${local.database}/*",
    ]
  }
  statement {
    sid       = "ListLake"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = ["arn:aws:s3:::${local.bucket}"]
  }
  statement {
    sid       = "ReadRaw"
    actions   = ["s3:GetObject"]
    resources = ["arn:aws:s3:::${local.bucket}/raw/*"]
  }
  statement {
    sid       = "WriteCurated"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:AbortMultipartUpload"]
    resources = ["arn:aws:s3:::${local.bucket}/curated/*", "arn:aws:s3:::${local.bucket}/athena-results/*"]
  }
  statement {
    sid       = "Logs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.job.arn}:*"]
  }
}

resource "aws_iam_role_policy" "job" {
  role   = aws_iam_role.job.id
  policy = data.aws_iam_policy_document.job.json
}

resource "aws_lambda_function" "job" {
  function_name    = local.name
  role             = aws_iam_role.job.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "main.handler"
  filename         = data.archive_file.job.output_path
  source_code_hash = data.archive_file.job.output_base64sha256
  timeout          = 300
  memory_size      = 256
  environment {
    variables = { ENGINE = "athena", DATABASE = local.database, WORKGROUP = local.workgroup, BUCKET = local.bucket }
  }
  depends_on = [aws_cloudwatch_log_group.job, aws_iam_role_policy.job]
}

# Scheduler からの呼び出しは非同期。品質の問題は、やり直しても直らないので、Lambda 側でもやり直さない
resource "aws_lambda_function_event_invoke_config" "job" {
  function_name          = aws_lambda_function.job.function_name
  maximum_retry_attempts = 0
}

# ---- 毎朝6時（日本時間） ----
data "aws_iam_policy_document" "scheduler_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "aws:SourceAccount"
      values   = [data.aws_caller_identity.me.account_id]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "${local.name}-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_assume.json
}

resource "aws_iam_role_policy" "scheduler" {
  role = aws_iam_role.scheduler.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "lambda:InvokeFunction", Resource = aws_lambda_function.job.arn }]
  })
}

resource "aws_scheduler_schedule" "daily" {
  name                         = local.name
  schedule_expression          = "cron(0 6 * * ? *)"
  schedule_expression_timezone = "Asia/Tokyo"
  flexible_time_window {
    mode = "OFF"
  }
  target {
    arn      = aws_lambda_function.job.arn
    role_arn = aws_iam_role.scheduler.arn
    input    = jsonencode({}) # 日付なし ＝ 前日（日本時間）
    retry_policy {
      maximum_retry_attempts = 2 # 呼び出しそのものの失敗（混雑など）だけ、やり直す
    }
  }
}

# ---- 失敗に気づく（R5） ----
resource "aws_sns_topic" "alarm" {
  name = "${local.name}-alarm"
}

resource "aws_sns_topic_subscription" "email" {
  count     = var.alarm_email == "" ? 0 : 1
  topic_arn = aws_sns_topic.alarm.arn
  protocol  = "email"
  endpoint  = var.alarm_email
}

resource "aws_cloudwatch_metric_alarm" "failed" {
  alarm_name          = "${local.name}-failed"
  alarm_description   = "毎朝の集計が失敗した。ログ（issues）を見て、届いたデータを確かめる"
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  dimensions          = { FunctionName = aws_lambda_function.job.function_name }
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alarm.arn]
}

output "function_name" {
  value = aws_lambda_function.job.function_name
}
