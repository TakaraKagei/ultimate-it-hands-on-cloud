# AWS Backup：東京で毎日取り、大阪のロックしたボールトへコピーする
resource "aws_backup_vault" "tokyo" {
  name          = "${var.name}-tokyo"
  force_destroy = true
}

resource "aws_backup_vault" "osaka" {
  provider      = aws.osaka
  name          = "${var.name}-osaka"
  force_destroy = true
}

# ボールトロック：changeable_for_days を書かないとガバナンスモード（権限があれば外せる）。
# 本番では changeable_for_days を書いてコンプライアンスモードにする（猶予が過ぎると、だれも外せない）
resource "aws_backup_vault_lock_configuration" "osaka" {
  provider           = aws.osaka
  backup_vault_name  = aws_backup_vault.osaka.name
  min_retention_days = var.lock_min_days
  max_retention_days = 35
}

resource "aws_backup_plan" "daily" {
  name = "${var.name}-daily"
  rule {
    rule_name         = "daily"
    target_vault_name = aws_backup_vault.tokyo.name
    schedule          = "cron(0 18 * * ? *)" # 毎日 3:00（日本時間）
    lifecycle {
      delete_after = 35
    }
    copy_action {
      destination_vault_arn = aws_backup_vault.osaka.arn
      lifecycle {
        delete_after = 35
      }
    }
  }
}

data "aws_iam_policy_document" "backup_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["backup.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "backup" {
  name               = "${var.name}-backup"
  assume_role_policy = data.aws_iam_policy_document.backup_assume.json
}

resource "aws_iam_role_policy_attachment" "backup" {
  role       = aws_iam_role.backup.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSBackupServiceRolePolicyForBackup"
}

resource "aws_iam_role_policy_attachment" "restore" {
  role       = aws_iam_role.backup.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSBackupServiceRolePolicyForRestores"
}

# タグ backup = daily が付いたものを、計画の対象にする
resource "aws_backup_selection" "daily" {
  name         = "${var.name}-daily"
  plan_id      = aws_backup_plan.daily.id
  iam_role_arn = aws_iam_role.backup.arn
  selection_tag {
    type  = "STRINGEQUALS"
    key   = "backup"
    value = "daily"
  }
}
