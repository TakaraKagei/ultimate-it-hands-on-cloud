# SMS の送り先サービスの API キー（予約の確認のSMSに使う）。最初の値は、ローテーションで作らせる
resource "aws_secretsmanager_secret" "sms" {
  name                    = "${var.name}/sms-api-key"
  description             = "SMS の送り先サービスの API キー"
  kms_key_id              = aws_kms_key.data.arn
  recovery_window_in_days = 0 # 教材では、消したらすぐ消える。本番は 7〜30 日にする
}

resource "aws_secretsmanager_secret_version" "sms_initial" {
  secret_id     = aws_secretsmanager_secret.sms.id
  secret_string = jsonencode({ api_key = "initial-placeholder" })
  lifecycle {
    ignore_changes = [secret_string] # ローテーションで変わるので、Terraform は追いかけない
  }
}

resource "aws_secretsmanager_secret_rotation" "sms" {
  secret_id           = aws_secretsmanager_secret.sms.id
  rotation_lambda_arn = aws_lambda_function.rotator.arn
  rotation_rules {
    automatically_after_days = var.rotation_days
  }
  depends_on = [aws_lambda_permission.rotator, aws_secretsmanager_secret_version.sms_initial]
}
