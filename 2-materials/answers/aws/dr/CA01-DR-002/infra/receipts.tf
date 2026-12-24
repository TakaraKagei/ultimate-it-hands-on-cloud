# 証憑のバケット：バージョン管理と Object Lock。新しいバージョンは、決めた日数のあいだ消せない
resource "random_id" "suffix" {
  byte_length = 3
}

resource "aws_s3_bucket" "receipts" {
  bucket              = "${var.name}-receipts-${random_id.suffix.hex}"
  object_lock_enabled = true # 作るときにしか決められない。バージョン管理も一緒に有効になる
  force_destroy       = true
}

resource "aws_s3_bucket_public_access_block" "receipts" {
  bucket                  = aws_s3_bucket.receipts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# 練習はガバナンスモード（権限があれば外せる）。本番の証憑は COMPLIANCE で10年（years = 10）
resource "aws_s3_bucket_object_lock_configuration" "receipts" {
  bucket = aws_s3_bucket.receipts.id
  rule {
    default_retention {
      mode = "GOVERNANCE"
      days = var.receipts_lock_days
    }
  }
}
