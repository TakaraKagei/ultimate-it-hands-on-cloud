# 本番の VPC。インターネットゲートウェイも NAT ゲートウェイも作らない（出口がない）
resource "aws_vpc" "prod" {
  cidr_block           = "10.16.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true # インターフェース型エンドポイントの名前（プライベート DNS）に要る
  tags                 = { Name = "${var.name}-prod" }
}

locals {
  subnets = {
    app-a = { cidr = "10.16.0.0/22", az = "ap-northeast-1a" }
    app-c = { cidr = "10.16.4.0/22", az = "ap-northeast-1c" }
  }
}

resource "aws_subnet" "app" {
  for_each          = local.subnets
  vpc_id            = aws_vpc.prod.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
  tags              = { Name = "${var.name}-${each.key}" }
}

# ルートは VPC の中だけ（local）。インターネットへの行はない
resource "aws_route_table" "private" {
  vpc_id = aws_vpc.prod.id
  tags   = { Name = "${var.name}-private" }
}

resource "aws_route_table_association" "app" {
  for_each       = aws_subnet.app
  subnet_id      = each.value.id
  route_table_id = aws_route_table.private.id
}

data "aws_ec2_managed_prefix_list" "s3" {
  name = "com.amazonaws.ap-northeast-1.s3"
}

# アプリ（Lambda）の出口：VPC の中の 443 と、S3 のアドレスの一覧の 443 だけ
resource "aws_security_group" "app" {
  name   = "${var.name}-app"
  vpc_id = aws_vpc.prod.id
}

resource "aws_vpc_security_group_egress_rule" "to_vpc" {
  security_group_id = aws_security_group.app.id
  cidr_ipv4         = aws_vpc.prod.cidr_block
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_security_group_egress_rule" "to_s3" {
  security_group_id = aws_security_group.app.id
  prefix_list_id    = data.aws_ec2_managed_prefix_list.s3.id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}
