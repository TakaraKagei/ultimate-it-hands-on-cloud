output "db_arn" {
  value = aws_db_instance.journal.arn
}

output "db_endpoint" {
  value = aws_db_instance.journal.address
}

output "db_secret_arn" {
  value = aws_db_instance.journal.master_user_secret[0].secret_arn
}

output "tokyo_vault" {
  value = aws_backup_vault.tokyo.name
}

output "osaka_vault_arn" {
  value = aws_backup_vault.osaka.arn
}

output "backup_role_arn" {
  value = aws_iam_role.backup.arn
}

output "receipts_bucket" {
  value = aws_s3_bucket.receipts.id
}
