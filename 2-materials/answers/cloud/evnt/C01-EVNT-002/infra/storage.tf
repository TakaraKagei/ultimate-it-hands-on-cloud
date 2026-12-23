# 原本のバケット（公開しない。7日で消す）
resource "aws_s3_bucket" "upload" {
  bucket        = "${var.name}-upload-${var.suffix}"
  force_destroy = true
}

# 出力のバケット。原本と分けるので、書き出しで通知が来ない（再帰ループにならない）
resource "aws_s3_bucket" "public" {
  bucket        = "${var.name}-public-${var.suffix}"
  force_destroy = true
}

# どちらも、バケットの直接の公開は止める。表示は CDN（01章の CloudFront）から配る
resource "aws_s3_bucket_public_access_block" "all" {
  for_each                = { upload = aws_s3_bucket.upload.id, public = aws_s3_bucket.public.id }
  bucket                  = each.value
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "upload" {
  bucket = aws_s3_bucket.upload.id
  rule {
    id     = "expire-originals"
    status = "Enabled"
    filter { prefix = "uploads/" }
    expiration { days = var.upload_retention_days }
    abort_incomplete_multipart_upload { days_after_initiation = 1 }
  }
}

# 写真ごとの処理の状態（2回目の通知を見分ける、撮影日時で並べる）
resource "aws_dynamodb_table" "state" {
  name         = "${var.name}-state"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "photo_id"
  attribute {
    name = "photo_id"
    type = "S"
  }
}
