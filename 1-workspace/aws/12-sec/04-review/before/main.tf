# あおば内科クリニック：委託先が3年前に書いた Terraform（このまま apply しない）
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

# 保険証の写真
resource "aws_s3_bucket" "photos" {
  bucket = "aoba-photos-example"
}

resource "aws_s3_bucket_public_access_block" "photos" {
  bucket                  = aws_s3_bucket.photos.id
  block_public_acls       = false
  block_public_policy     = false
  ignore_public_acls      = false
  restrict_public_buckets = false
}

resource "aws_s3_bucket_policy" "photos" {
  bucket = aws_s3_bucket.photos.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "PublicRead"
      Effect    = "Allow"
      Principal = "*"
      Action    = "s3:GetObject"
      Resource  = "arn:aws:s3:::aoba-photos-example/*"
    }]
  })
}

# 毎晩の予約の CSV
resource "aws_s3_bucket" "backup" {
  bucket = "aoba-backup-example"
}

# 予約のデータベース
resource "aws_db_instance" "reservations" {
  identifier          = "aoba-reservations"
  engine              = "postgres"
  instance_class      = "db.t4g.micro"
  allocated_storage   = 20
  username            = "aoba"
  password            = "Aoba2024!"
  publicly_accessible = true
  storage_encrypted   = false
  skip_final_snapshot = true
}

# サーバーにログインするための入口
resource "aws_security_group" "app" {
  name = "aoba-app"
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

# アプリの権限
resource "aws_iam_policy" "app" {
  name = "aoba-app"
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "*", Resource = "*" }]
  })
}
