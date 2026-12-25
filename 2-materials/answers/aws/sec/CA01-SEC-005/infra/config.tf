data "aws_caller_identity" "me" {}

resource "random_id" "suffix" {
  byte_length = 3
}

# Config が設定の記録を置くバケット
resource "aws_s3_bucket" "config" {
  bucket        = "${var.name}-config-${random_id.suffix.hex}"
  force_destroy = true # 教材では、確かめたら消す
}

resource "aws_s3_bucket_public_access_block" "config" {
  bucket                  = aws_s3_bucket.config.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_policy" "config" {
  bucket = aws_s3_bucket.config.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "ConfigCheckAcl"
        Effect    = "Allow"
        Principal = { Service = "config.amazonaws.com" }
        Action    = ["s3:GetBucketAcl", "s3:ListBucket"]
        Resource  = aws_s3_bucket.config.arn
        Condition = { StringEquals = { "AWS:SourceAccount" = data.aws_caller_identity.me.account_id } }
      },
      {
        Sid       = "ConfigWrite"
        Effect    = "Allow"
        Principal = { Service = "config.amazonaws.com" }
        Action    = "s3:PutObject"
        Resource  = "${aws_s3_bucket.config.arn}/AWSLogs/${data.aws_caller_identity.me.account_id}/Config/*"
        Condition = { StringEquals = { "s3:x-amz-acl" = "bucket-owner-full-control", "AWS:SourceAccount" = data.aws_caller_identity.me.account_id } }
      }
    ]
  })
}

# Config が設定を読むためのロール
resource "aws_iam_role" "config" {
  name = "${var.name}-config"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "config.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "config" {
  role       = aws_iam_role.config.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWS_ConfigRole"
}

# 記録するのは、決めた種類だけ（記録した項目の数で費用がかかる）
resource "aws_config_configuration_recorder" "main" {
  name     = var.name
  role_arn = aws_iam_role.config.arn
  recording_group {
    all_supported                 = false
    include_global_resource_types = false
    resource_types                = var.recorded_types
    recording_strategy {
      use_only = "INCLUSION_BY_RESOURCE_TYPES"
    }
  }
}

resource "aws_config_delivery_channel" "main" {
  name           = var.name
  s3_bucket_name = aws_s3_bucket.config.bucket
  depends_on     = [aws_config_configuration_recorder.main, aws_s3_bucket_policy.config]
}

resource "aws_config_configuration_recorder_status" "main" {
  name       = aws_config_configuration_recorder.main.name
  is_enabled = true
  depends_on = [aws_config_delivery_channel.main]
}

# 決まり（AWS が用意したルール）
locals {
  rules = {
    restricted-ssh               = "INCOMING_SSH_DISABLED"            # SSH を 0.0.0.0/0 に開けていない
    s3-bucket-public-read        = "S3_BUCKET_PUBLIC_READ_PROHIBITED" # だれでも読めるバケットがない
    s3-bucket-versioning-enabled = "S3_BUCKET_VERSIONING_ENABLED"     # 消しても前の版に戻せる
  }
}

resource "aws_config_config_rule" "rule" {
  for_each = local.rules
  name     = "${var.name}-${each.key}"
  source {
    owner             = "AWS"
    source_identifier = each.value
  }
  depends_on = [aws_config_configuration_recorder_status.main]
}
