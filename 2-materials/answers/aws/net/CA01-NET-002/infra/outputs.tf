output "function" {
  value = aws_lambda_function.probe.function_name
}

output "data_bucket" {
  value = aws_s3_bucket.data.id
}

output "outside_bucket" {
  value = aws_s3_bucket.outside.id
}
