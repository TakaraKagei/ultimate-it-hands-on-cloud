output "role_arn" {
  description = "GitHub のリポジトリ変数 AWS_ROLE_ARN に入れる"
  value       = aws_iam_role.deploy.arn
}

output "subject" {
  value = local.subject
}
