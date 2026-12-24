output "aws_instance" {
  value = aws_instance.peer.id
}

output "gcp_instance" {
  value = google_compute_instance.peer.name
}

output "vpn_connection" {
  value = aws_vpn_connection.gcp.id
}

output "router" {
  value = google_compute_router.main.name
}
