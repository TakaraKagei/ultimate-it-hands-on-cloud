output "instance" {
  value = aws_instance.probe.id
}

output "zone_id" {
  value = aws_route53_zone.internal.zone_id
}
