output "domain" {
  description = "CloudFront のドメイン名（verify.sh の DOMAIN）"
  value       = aws_cloudfront_distribution.site.domain_name
}

output "distribution_id" {
  description = "無効化（create-invalidation）に使う"
  value       = aws_cloudfront_distribution.site.id
}

output "site_bucket" {
  description = "サイトのファイルを置くバケット（verify.sh の BUCKET）"
  value       = aws_s3_bucket.site.bucket
}

output "logs_bucket" {
  value = aws_s3_bucket.logs.bucket
}
