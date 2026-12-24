# テナント1つ分：バケット・そのバケットだけを読めるロール・名前空間のサービスアカウントとの関連付け
resource "aws_s3_bucket" "this" {
  bucket        = "uitho-shift-${var.id}-${var.suffix}"
  force_destroy = true
  tags          = { tenant = var.id }
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket                  = aws_s3_bucket.this.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_object" "shifts" {
  bucket       = aws_s3_bucket.this.id
  key          = "shifts.json"
  source       = var.shifts_file
  etag         = filemd5(var.shifts_file)
  content_type = "application/json"
}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRole", "sts:TagSession"]
    principals {
      type        = "Service"
      identifiers = ["pods.eks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "this" {
  name               = "uitho-shift-tenant-${var.id}"
  assume_role_policy = data.aws_iam_policy_document.trust.json
}

data "aws_iam_policy_document" "read" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.this.arn}/*"]
  }
}

resource "aws_iam_role_policy" "read" {
  name   = "read-own-bucket"
  role   = aws_iam_role.this.id
  policy = data.aws_iam_policy_document.read.json
}

# tenant-<id> 名前空間の api サービスアカウントで動く Pod だけが、このロールを使える
resource "aws_eks_pod_identity_association" "this" {
  cluster_name    = var.cluster_name
  namespace       = "tenant-${var.id}"
  service_account = "api"
  role_arn        = aws_iam_role.this.arn
}
