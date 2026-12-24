# S3：ゲートウェイ型（無料）。ルート表に「S3 のアドレスはエンドポイントへ」の行が足される
resource "aws_vpc_endpoint" "s3" {
  count             = var.enable_s3_endpoint ? 1 : 0
  vpc_id            = aws_vpc.prod.id
  service_name      = "com.amazonaws.ap-northeast-1.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = [aws_route_table.private.id]

  # エンドポイントの道を通れるのは、このシステムのバケットだけ（ほかのバケットへ持ち出させない）
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "OnlyOurBucket"
      Effect    = "Allow"
      Principal = "*"
      Action    = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"]
      Resource  = [aws_s3_bucket.data.arn, "${aws_s3_bucket.data.arn}/*"]
    }]
  })
  tags = { Name = "${var.name}-s3" }
}

# STS：インターフェース型（PrivateLink）。サブネットに口（ENI）ができ、名前が内側のアドレスを指す
resource "aws_security_group" "endpoint" {
  name   = "${var.name}-endpoint"
  vpc_id = aws_vpc.prod.id
}

resource "aws_vpc_security_group_ingress_rule" "endpoint_443" {
  security_group_id = aws_security_group.endpoint.id
  cidr_ipv4         = aws_vpc.prod.cidr_block
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_endpoint" "sts" {
  count               = var.enable_sts_endpoint ? 1 : 0
  vpc_id              = aws_vpc.prod.id
  service_name        = "com.amazonaws.ap-northeast-1.sts"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = [aws_subnet.app["app-a"].id] # 費用のため1つのゾーンだけ
  security_group_ids  = [aws_security_group.endpoint.id]
  private_dns_enabled = true
  tags                = { Name = "${var.name}-sts" }
}
