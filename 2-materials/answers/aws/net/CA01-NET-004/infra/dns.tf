# 社内だけの名前：VPC に関連付けた限定公開ゾーン（プライベートホストゾーン）
resource "aws_route53_zone" "internal" {
  name = var.zone
  vpc {
    vpc_id = aws_vpc.main.id
  }
  force_destroy = true
}

resource "aws_route53_record" "api" {
  zone_id = aws_route53_zone.internal.zone_id
  name    = "api.factory.${var.zone}"
  type    = "A"
  ttl     = 60
  records = [aws_instance.probe.private_ip]
}

# 別名（CNAME）：db を api に向ける
resource "aws_route53_record" "db" {
  zone_id = aws_route53_zone.internal.zone_id
  name    = "db.factory.${var.zone}"
  type    = "CNAME"
  ttl     = 60
  records = ["api.factory.${var.zone}"]
}

# 公開されている名前と同じ名前のゾーン：VPC の中では、公開の名前が見えなくなる
resource "aws_route53_zone" "shadow" {
  count = var.shadow_zone == "" ? 0 : 1
  name  = var.shadow_zone
  vpc {
    vpc_id = aws_vpc.main.id
  }
  force_destroy = true
}

resource "aws_route53_record" "shadow_api" {
  count   = var.shadow_zone == "" ? 0 : 1
  zone_id = aws_route53_zone.shadow[0].zone_id
  name    = "api.${var.shadow_zone}"
  type    = "A"
  ttl     = 60
  records = ["10.16.0.100"]
}
