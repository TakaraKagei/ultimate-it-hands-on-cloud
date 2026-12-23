output "url" {
  value = "http://${aws_lb.main.dns_name}"
}

output "asg_name" {
  value = aws_autoscaling_group.app.name
}

output "db_identifier" {
  value = aws_db_instance.main.identifier
}

output "target_group_arn" {
  value = aws_lb_target_group.app.arn
}
