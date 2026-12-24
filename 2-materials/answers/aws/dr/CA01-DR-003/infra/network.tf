# 大阪の受け皿：DB を戻す先のネットワーク（DB そのものは、訓練のときにバックアップから作る）
data "aws_availability_zones" "here" {
  state = "available"
}

resource "aws_vpc" "dr" {
  cidr_block           = "10.31.0.0/16" # 東京（10.30.0.0/16）と重ならない
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = "${var.name}-dr" }
}

resource "aws_internet_gateway" "dr" {
  vpc_id = aws_vpc.dr.id
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.dr.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.dr.id
  }
}

resource "aws_subnet" "db" {
  count             = 2
  vpc_id            = aws_vpc.dr.id
  cidr_block        = cidrsubnet(aws_vpc.dr.cidr_block, 8, count.index)
  availability_zone = data.aws_availability_zones.here.names[count.index]
}

resource "aws_route_table_association" "db" {
  count          = 2
  subnet_id      = aws_subnet.db[count.index].id
  route_table_id = aws_route_table.public.id
}

resource "aws_db_subnet_group" "dr" {
  name       = "${var.name}-dr"
  subnet_ids = aws_subnet.db[*].id
}

resource "aws_security_group" "db" {
  name   = "${var.name}-dr-db"
  vpc_id = aws_vpc.dr.id
  ingress {
    description = "PostgreSQL from my PC only"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = ["${var.my_ip}/32"]
  }
}
