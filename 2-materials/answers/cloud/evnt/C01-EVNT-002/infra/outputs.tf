output "upload_bucket" {
  value = aws_s3_bucket.upload.id
}

output "public_bucket" {
  value = aws_s3_bucket.public.id
}

output "queue_url" {
  value = aws_sqs_queue.jobs.id
}

output "dlq_url" {
  value = aws_sqs_queue.dlq.id
}

output "state_table" {
  value = aws_dynamodb_table.state.name
}
