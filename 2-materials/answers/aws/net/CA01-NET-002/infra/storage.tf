resource "random_id" "suffix" {
  byte_length = 3
}

# 機械のデータを置くバケット
resource "aws_s3_bucket" "data" {
  bucket        = "${var.name}-data-${random_id.suffix.hex}"
  force_destroy = true
}

# ほかのバケット（持ち出し先の例）。アプリの IAM では読めるが、エンドポイントの道は通さない
resource "aws_s3_bucket" "outside" {
  bucket        = "${var.name}-outside-${random_id.suffix.hex}"
  force_destroy = true
}

resource "aws_s3_object" "outside" {
  bucket  = aws_s3_bucket.outside.id
  key     = "hello.txt"
  content = "outside"
}

resource "aws_s3_bucket_public_access_block" "all" {
  for_each                = { data = aws_s3_bucket.data.id, outside = aws_s3_bucket.outside.id }
  bucket                  = each.value
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# データの読み書きは、エンドポイントを通ったときだけ（管理者でも、外からは読めない）
resource "aws_s3_bucket_policy" "data" {
  count  = var.enable_s3_endpoint ? 1 : 0
  bucket = aws_s3_bucket.data.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "OnlyViaEndpoint"
      Effect    = "Deny"
      Principal = "*"
      Action    = ["s3:GetObject", "s3:PutObject"]
      Resource  = "${aws_s3_bucket.data.arn}/*"
      Condition = { StringNotEquals = { "aws:SourceVpce" = aws_vpc_endpoint.s3[0].id } }
    }]
  })
  depends_on = [aws_s3_bucket_public_access_block.all]
}
