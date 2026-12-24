data "aws_caller_identity" "me" {}

locals {
  account = data.aws_caller_identity.me.account_id
}

# 鍵を「管理する人」のロール：鍵の設定は変えられるが、データは復号できない
resource "aws_iam_role" "key_admin" {
  name = "${var.name}-key-admin"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { AWS = data.aws_caller_identity.me.arn }, Action = "sts:AssumeRole" }]
  })
}

# 鍵を使えない読み手のロール：S3 は読めるが、鍵のポリシーに入っていない
resource "aws_iam_role" "no_key_reader" {
  name = "${var.name}-no-key-reader"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { AWS = data.aws_caller_identity.me.arn }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy" "no_key_reader" {
  role = aws_iam_role.no_key_reader.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["s3:GetObject", "s3:ListBucket"], Resource = [aws_s3_bucket.photos.arn, "${aws_s3_bucket.photos.arn}/*"] }]
  })
}

resource "aws_kms_key" "data" {
  description             = "あおば内科クリニックの患者さんのデータを守る鍵"
  enable_key_rotation     = true
  rotation_period_in_days = 365
  deletion_window_in_days = var.deletion_window_days

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        # これがないと、だれも鍵を管理できなくなる（アカウントの IAM に任せる、という意味）
        Sid       = "AccountRoot"
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${local.account}:root" }
        Action    = "kms:*"
        Resource  = "*"
      },
      {
        Sid       = "KeyAdministrators"
        Effect    = "Allow"
        Principal = { AWS = aws_iam_role.key_admin.arn }
        Action = ["kms:Describe*", "kms:List*", "kms:Get*", "kms:Enable*", "kms:Disable*", "kms:Put*", "kms:Update*",
        "kms:Revoke*", "kms:TagResource", "kms:UntagResource", "kms:ScheduleKeyDeletion", "kms:CancelKeyDeletion", "kms:RotateKeyOnDemand"]
        Resource = "*"
      },
      {
        # 使うもの：アプリのロールが、S3・DynamoDB・Secrets Manager を通したときだけ
        Sid       = "KeyUsersThroughServices"
        Effect    = "Allow"
        Principal = { AWS = [aws_iam_role.app.arn, aws_iam_role.rotator.arn] }
        Action    = ["kms:Encrypt", "kms:Decrypt", "kms:ReEncrypt*", "kms:GenerateDataKey*", "kms:DescribeKey"]
        Resource  = "*"
        Condition = {
          StringEquals = {
            "kms:ViaService" = ["s3.ap-northeast-1.amazonaws.com", "dynamodb.ap-northeast-1.amazonaws.com", "secretsmanager.ap-northeast-1.amazonaws.com"]
          }
        }
      },
    ]
  })
}

resource "aws_kms_alias" "data" {
  name          = "alias/${var.name}-data"
  target_key_id = aws_kms_key.data.key_id
}
