output "subnet_group" {
  value = aws_db_subnet_group.dr.name
}

output "security_group" {
  value = aws_security_group.db.id
}
