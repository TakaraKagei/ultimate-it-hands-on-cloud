# 出口のない VPC（02 と同じ作り）。名前を引くのは VPC の DNS（Route 53 Resolver）
resource "aws_vpc" "main" {
  cidr_block           = "10.16.0.0/16"
  enable_dns_support   = true # VPC の DNS（10.16.0.2）を使う
  enable_dns_hostnames = true
  tags                 = { Name = "${var.name}-dns" }
}

resource "aws_subnet" "app" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.16.0.0/22"
  availability_zone = "ap-northeast-1a"
  tags              = { Name = "${var.name}-dns" }
}

resource "aws_security_group" "probe" {
  name   = "${var.name}-dns-probe"
  vpc_id = aws_vpc.main.id
  # 入口も出口も規則なし。名前を引くのは VPC の DNS なので、セキュリティグループの規則は要らない
}

data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

resource "aws_instance" "probe" {
  ami                         = data.aws_ssm_parameter.al2023.value
  instance_type               = "t4g.nano"
  subnet_id                   = aws_subnet.app.id
  vpc_security_group_ids      = [aws_security_group.probe.id]
  associate_public_ip_address = false
  metadata_options {
    http_tokens = "required"
  }
  user_data = <<-EOT
    #!/bin/bash
    mkdir -p /opt/probe
    cat > /opt/probe/dnsprobe.py <<'PY'
    ${file("${path.module}/../probe/dnsprobe.py")}
    PY
    systemd-run --unit=dnsprobe python3 /opt/probe/dnsprobe.py --loop --console /dev/console \
      api.factory.${var.zone} db.factory.${var.zone} nothing.${var.zone} \
      api.${var.shadow_zone} www.${var.shadow_zone} ${var.shadow_zone} aws.amazon.com
  EOT
  user_data_replace_on_change = true
  tags                        = { Name = "${var.name}-dns-probe" }
}
