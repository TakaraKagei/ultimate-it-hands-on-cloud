# あおば内科クリニック：レビューで直した Terraform（CA01-SEC-004）
# terraform plan は、認証情報なしで動くようにしてある（AWS には何も作らない）

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region                      = "ap-northeast-1"
  access_key                  = "plan-only"
  secret_key                  = "plan-only"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

# 患者さんのデータを守る鍵（02 と同じ考え方）
resource "aws_kms_key" "data" {
  description             = "aoba patient data"
  enable_key_rotation     = true
  deletion_window_in_days = 30
}

# 保険証の写真：公開をやめ、アプリが署名付き URL で見せる（PublicRead のポリシーは消した）
resource "aws_s3_bucket" "photos" {
  bucket = "aoba-photos-example"
}

resource "aws_s3_bucket_public_access_block" "photos" {
  bucket                  = aws_s3_bucket.photos.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "photos" {
  bucket = aws_s3_bucket.photos.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.data.arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_policy" "photos" {
  bucket = aws_s3_bucket.photos.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "DenyNonTLS"
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource  = ["arn:aws:s3:::aoba-photos-example", "arn:aws:s3:::aoba-photos-example/*"]
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}

# 毎晩の予約の CSV
resource "aws_s3_bucket" "backup" {
  bucket = "aoba-backup-example"
}

resource "aws_s3_bucket_public_access_block" "backup" {
  bucket                  = aws_s3_bucket.backup.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "backup" {
  bucket = aws_s3_bucket.backup.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.data.arn
    }
    bucket_key_enabled = true
  }
}

# 予約のデータベース：インターネットから切り離し、暗号化し、パスワードは Secrets Manager に任せる
resource "aws_db_instance" "reservations" {
  identifier                  = "aoba-reservations"
  engine                      = "postgres"
  instance_class              = "db.t4g.micro"
  allocated_storage           = 20
  username                    = "aoba"
  manage_master_user_password = true
  publicly_accessible         = false
  storage_encrypted           = true
  kms_key_id                  = aws_kms_key.data.arn
  skip_final_snapshot         = true
}

# 入口は HTTPS だけ。サーバーに入るときは SSH ではなく、Session Manager を使う
resource "aws_security_group" "app" {
  name = "aoba-app"
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# アプリの権限：写真の読み書きと、予約の読み書きだけ
resource "aws_iam_policy" "app" {
  name = "aoba-app"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = "arn:aws:s3:::aoba-photos-example/photos/*" },
      { Effect = "Allow", Action = ["kms:GenerateDataKey", "kms:Decrypt"], Resource = aws_kms_key.data.arn },
    ]
  })
}
