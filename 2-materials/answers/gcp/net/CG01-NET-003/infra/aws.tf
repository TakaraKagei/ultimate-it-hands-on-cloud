# AWS 側：出口のない VPC と、相手を試すサーバー
resource "aws_vpc" "main" {
  cidr_block           = var.aws_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "${var.name}-vpn-aws" }
}

resource "aws_subnet" "main" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(var.aws_cidr, 8, 0)
  availability_zone = "ap-northeast-1a"
  tags              = { Name = "${var.name}-vpn-aws" }
}

resource "aws_route_table" "main" {
  vpc_id = aws_vpc.main.id
  tags   = { Name = "${var.name}-vpn-aws" }
}

resource "aws_route_table_association" "main" {
  subnet_id      = aws_subnet.main.id
  route_table_id = aws_route_table.main.id
}

# BGP で教わった道を、ルート表に自動で入れる
resource "aws_vpn_gateway_route_propagation" "main" {
  vpn_gateway_id = aws_vpn_gateway.main.id
  route_table_id = aws_route_table.main.id
}

resource "aws_security_group" "peer" {
  name   = "${var.name}-vpn-peer"
  vpc_id = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "from_gcp" {
  for_each          = { http = { proto = "tcp", from = 8080, to = 8080 }, icmp = { proto = "icmp", from = -1, to = -1 } }
  security_group_id = aws_security_group.peer.id
  cidr_ipv4         = var.gcp_cidr
  ip_protocol       = each.value.proto
  from_port         = each.value.from
  to_port           = each.value.to
}

resource "aws_vpc_security_group_egress_rule" "to_gcp" {
  security_group_id = aws_security_group.peer.id
  cidr_ipv4         = var.gcp_cidr
  ip_protocol       = "tcp"
  from_port         = 8080
  to_port           = 8080
}

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

# 2台のサーバーは、お互いのアドレスを知る必要がある。決まったアドレスにして、作る順の輪をなくす
locals {
  aws_peer_ip = cidrhost(aws_subnet.main.cidr_block, 10)
  gcp_peer_ip = cidrhost(var.gcp_cidr, 10)
}

resource "aws_instance" "peer" {
  ami                         = data.aws_ssm_parameter.al2023.value
  instance_type               = "t4g.nano"
  subnet_id                   = aws_subnet.main.id
  vpc_security_group_ids      = [aws_security_group.peer.id]
  private_ip                  = local.aws_peer_ip
  associate_public_ip_address = false
  metadata_options {
    http_tokens = "required"
  }
  user_data = templatefile("${path.module}/startup.sh.tftpl", {
    peer_py = file("${path.module}/../peer/peer.py")
    cloud   = "aws"
    target  = local.gcp_peer_ip
    console = "/dev/console"
  })
  user_data_replace_on_change = true
  tags                        = { Name = "${var.name}-vpn-peer" }
}
