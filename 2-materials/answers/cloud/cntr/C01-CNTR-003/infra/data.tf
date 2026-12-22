resource "aws_dynamodb_table" "checkins" {
  name         = var.name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "member_id"
  range_key    = "checked_at"

  attribute {
    name = "member_id"
    type = "S"
  }
  attribute {
    name = "checked_at"
    type = "S"
  }

  point_in_time_recovery {
    enabled = true
  }
}

# QR の秘密。apply のときだけ作り、状態ファイルに残さない
ephemeral "random_password" "qr" {
  length  = 64
  special = false
}

resource "aws_secretsmanager_secret" "qr" {
  name                    = "${var.name}/qr-secret"
  recovery_window_in_days = 0 # 練習用。本番では7日以上（消しても戻せるように）
}

resource "aws_secretsmanager_secret_version" "qr" {
  secret_id                = aws_secretsmanager_secret.qr.id
  secret_string_wo         = ephemeral.random_password.qr.result
  secret_string_wo_version = 1
}
