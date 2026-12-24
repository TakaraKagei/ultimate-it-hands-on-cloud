# VPC の中から、どこに届くかを試す Lambda
data "archive_file" "probe" {
  type        = "zip"
  source_file = "${path.module}/../probe/probe.py"
  output_path = "${path.module}/probe.zip"
}

resource "aws_iam_role" "probe" {
  name = "${var.name}-probe"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "vpc" {
  role       = aws_iam_role.probe.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

# IAM では、2つのバケットの両方を許す（止めるのはエンドポイントのポリシー）
resource "aws_iam_role_policy" "probe" {
  role = aws_iam_role.probe.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject", "s3:PutObject"]
      Resource = ["${aws_s3_bucket.data.arn}/*", "${aws_s3_bucket.outside.arn}/*"]
    }]
  })
}

resource "aws_lambda_function" "probe" {
  function_name    = "${var.name}-probe"
  role             = aws_iam_role.probe.arn
  runtime          = "python3.13"
  handler          = "probe.handler"
  filename         = data.archive_file.probe.output_path
  source_code_hash = data.archive_file.probe.output_base64sha256
  timeout          = 60
  vpc_config {
    subnet_ids         = [for s in aws_subnet.app : s.id]
    security_group_ids = [aws_security_group.app.id]
  }
  environment {
    variables = {
      DATA_BUCKET    = aws_s3_bucket.data.id
      OUTSIDE_BUCKET = aws_s3_bucket.outside.id
    }
  }
  depends_on = [aws_iam_role_policy_attachment.vpc]
}
