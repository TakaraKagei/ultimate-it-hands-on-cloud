data "aws_caller_identity" "me" {}

resource "random_id" "suffix" {
  byte_length = 3
}

# 記録の置き場所。アプリや人は、ここを読み書きできない
resource "aws_s3_bucket" "trail" {
  bucket        = "${var.name}-trail-${random_id.suffix.hex}"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "trail" {
  bucket                  = aws_s3_bucket.trail.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "trail" {
  bucket = aws_s3_bucket.trail.id
  rule {
    id     = "expire"
    status = "Enabled"
    filter {}
    expiration {
      days = var.retention_days
    }
  }
}

resource "aws_s3_bucket_policy" "trail" {
  bucket = aws_s3_bucket.trail.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "CloudTrailAclCheck"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:GetBucketAcl"
        Resource  = aws_s3_bucket.trail.arn
        Condition = { StringEquals = { "aws:SourceArn" = local.trail_arn } }
      },
      {
        Sid       = "CloudTrailWrite"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:PutObject"
        Resource  = "${aws_s3_bucket.trail.arn}/AWSLogs/${data.aws_caller_identity.me.account_id}/*"
        Condition = { StringEquals = { "s3:x-amz-acl" = "bucket-owner-full-control", "aws:SourceArn" = local.trail_arn } }
      },
      {
        Sid       = "DenyDelete"
        Effect    = "Deny"
        Principal = "*"
        Action    = ["s3:DeleteObject", "s3:DeleteObjectVersion"]
        Resource  = "${aws_s3_bucket.trail.arn}/*"
        Condition = { StringNotLike = { "aws:PrincipalArn" = "arn:aws:iam::${data.aws_caller_identity.me.account_id}:role/${var.name}-security-admin" } }
      },
    ]
  })
  depends_on = [aws_s3_bucket_public_access_block.trail]
}

locals {
  trail_arn = "arn:aws:cloudtrail:ap-northeast-1:${data.aws_caller_identity.me.account_id}:trail/${var.name}-trail"
}

# だれが、どの写真を見たか（S3 のデータイベント）。このバケットだけを記録する
resource "aws_cloudtrail" "this" {
  name                          = "${var.name}-trail"
  s3_bucket_name                = aws_s3_bucket.trail.id
  enable_log_file_validation    = true # 記録が書き換えられていないかを、あとで確かめられる
  is_multi_region_trail         = false
  include_global_service_events = false

  advanced_event_selector {
    name = "photos-data-events"
    field_selector {
      field  = "eventCategory"
      equals = ["Data"]
    }
    field_selector {
      field  = "resources.type"
      equals = ["AWS::S3::Object"]
    }
    field_selector {
      field       = "resources.ARN"
      starts_with = ["arn:aws:s3:::${var.photos_bucket}/"]
    }
  }
  # 管理の操作（書き込みだけ）。EventBridge で知らせるには、記録している証跡が要る
  advanced_event_selector {
    name = "management-write"
    field_selector {
      field  = "eventCategory"
      equals = ["Management"]
    }
    field_selector {
      field  = "readOnly"
      equals = ["false"]
    }
  }
  depends_on = [aws_s3_bucket_policy.trail]
}
