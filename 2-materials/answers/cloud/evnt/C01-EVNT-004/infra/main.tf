variable "name" {
  type    = string
  default = "uitho-book"
}

# ---- 外のサービスのまねっこ（services/main.py） ----
resource "aws_dynamodb_table" "calls" {
  name         = "${var.name}-calls"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "key"
  attribute {
    name = "key"
    type = "S"
  }
}

data "archive_file" "services" {
  type        = "zip"
  source_file = "${path.module}/../services/main.py"
  output_path = "${path.module}/build/services.zip"
}

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "services" {
  name               = "${var.name}-services"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_cloudwatch_log_group" "services" {
  name              = "/aws/lambda/${var.name}-services"
  retention_in_days = 7
}

data "aws_iam_policy_document" "services" {
  statement {
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem"]
    resources = [aws_dynamodb_table.calls.arn]
  }
  statement {
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.services.arn}:*"]
  }
}

resource "aws_iam_role_policy" "services" {
  role   = aws_iam_role.services.id
  policy = data.aws_iam_policy_document.services.json
}

resource "aws_lambda_function" "services" {
  function_name    = "${var.name}-services"
  role             = aws_iam_role.services.arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "main.handler"
  filename         = data.archive_file.services.output_path
  source_code_hash = data.archive_file.services.output_base64sha256
  timeout          = 15
  environment {
    variables = { CALLS_TABLE = aws_dynamodb_table.calls.name }
  }
  depends_on = [aws_cloudwatch_log_group.services, aws_iam_role_policy.services]
}

# ---- ワークフロー（Step Functions の標準ワークフロー） ----
data "aws_iam_policy_document" "sfn_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["states.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "sfn" {
  name               = "${var.name}-sfn"
  assume_role_policy = data.aws_iam_policy_document.sfn_assume.json
}

data "aws_iam_policy_document" "sfn" {
  statement {
    actions   = ["lambda:InvokeFunction"]
    resources = [aws_lambda_function.services.arn, "${aws_lambda_function.services.arn}:*"]
  }
}

resource "aws_iam_role_policy" "sfn" {
  role   = aws_iam_role.sfn.id
  policy = data.aws_iam_policy_document.sfn.json
}

resource "aws_sfn_state_machine" "order" {
  name       = "${var.name}-order"
  type       = "STANDARD" # 1回だけ動く・最大1年・実行の履歴が残る
  role_arn   = aws_iam_role.sfn.arn
  definition = templatefile("${path.module}/../statemachine.asl.json", { services_arn = aws_lambda_function.services.arn })
}

output "state_machine_arn" {
  value = aws_sfn_state_machine.order.arn
}
