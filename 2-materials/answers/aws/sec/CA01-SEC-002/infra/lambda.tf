data "archive_file" "app" {
  type        = "zip"
  source_dir  = "${path.module}/../app"
  output_path = "${path.module}/.build/app.zip"
}

locals {
  lambda_trust = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

# アプリ：予約を書き、写真の署名付き URL を作り、秘密の値を読む
resource "aws_iam_role" "app" {
  name               = "${var.name}-app"
  assume_role_policy = local.lambda_trust
}

resource "aws_iam_role_policy_attachment" "app_logs" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "app" {
  role = aws_iam_role.app.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["dynamodb:PutItem", "dynamodb:GetItem"], Resource = aws_dynamodb_table.reservations.arn },
      { Effect = "Allow", Action = ["s3:PutObject", "s3:GetObject"], Resource = "${aws_s3_bucket.photos.arn}/photos/*" },
      { Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = aws_secretsmanager_secret.sms.arn },
    ]
  })
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/aws/lambda/${var.name}-app"
  retention_in_days = 7
}

resource "aws_lambda_function" "app" {
  function_name    = "${var.name}-app"
  role             = aws_iam_role.app.arn
  runtime          = "python3.13"
  handler          = "app.handler"
  filename         = data.archive_file.app.output_path
  source_code_hash = data.archive_file.app.output_base64sha256
  timeout          = 10
  environment {
    variables = {
      TABLE      = aws_dynamodb_table.reservations.name
      BUCKET     = aws_s3_bucket.photos.id
      SECRET_ID  = aws_secretsmanager_secret.sms.arn
      CACHE_SECS = "300"
    }
  }
  depends_on = [aws_cloudwatch_log_group.app]
}

# ローテーション：新しい API キーを作り、送り先に登録し、確かめてから切り替える
resource "aws_iam_role" "rotator" {
  name               = "${var.name}-rotator"
  assume_role_policy = local.lambda_trust
}

resource "aws_iam_role_policy_attachment" "rotator_logs" {
  role       = aws_iam_role.rotator.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "rotator" {
  role = aws_iam_role.rotator.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:DescribeSecret", "secretsmanager:GetSecretValue", "secretsmanager:PutSecretValue", "secretsmanager:UpdateSecretVersionStage"]
      Resource = aws_secretsmanager_secret.sms.arn
    }]
  })
}

resource "aws_cloudwatch_log_group" "rotator" {
  name              = "/aws/lambda/${var.name}-rotator"
  retention_in_days = 7
}

resource "aws_lambda_function" "rotator" {
  function_name    = "${var.name}-rotator"
  role             = aws_iam_role.rotator.arn
  runtime          = "python3.13"
  handler          = "rotator.handler"
  filename         = data.archive_file.app.output_path
  source_code_hash = data.archive_file.app.output_base64sha256
  timeout          = 30
  depends_on       = [aws_cloudwatch_log_group.rotator]
}

resource "aws_lambda_permission" "rotator" {
  statement_id  = "SecretsManagerInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.rotator.function_name
  principal     = "secretsmanager.amazonaws.com"
  source_arn    = aws_secretsmanager_secret.sms.arn
}
