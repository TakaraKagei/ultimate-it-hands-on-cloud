output "detector_id" {
  value = aws_guardduty_detector.main.id
}

output "alerts_queue_url" {
  value = aws_sqs_queue.alerts.url
}

output "config_rules" {
  value = [for r in aws_config_config_rule.rule : r.name]
}
