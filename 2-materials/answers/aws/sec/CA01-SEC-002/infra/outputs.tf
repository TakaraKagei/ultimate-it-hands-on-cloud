output "bucket" { value = aws_s3_bucket.photos.id }
output "table" { value = aws_dynamodb_table.reservations.name }
output "key_arn" { value = aws_kms_key.data.arn }
output "secret_arn" { value = aws_secretsmanager_secret.sms.arn }
output "app_function" { value = aws_lambda_function.app.function_name }
output "key_admin_role" { value = aws_iam_role.key_admin.arn }
output "no_key_reader_role" { value = aws_iam_role.no_key_reader.arn }
