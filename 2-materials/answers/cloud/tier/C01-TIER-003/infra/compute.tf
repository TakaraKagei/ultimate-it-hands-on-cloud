data "aws_ssm_parameter" "al2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}

data "aws_iam_policy_document" "ec2_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "app" {
  name               = "${var.name}-app"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume.json
}

# Session Manager で入るための、AWS 管理のポリシー
resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.app.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# データベースのパスワードの入った秘密だけを読める
data "aws_iam_policy_document" "read_db_secret" {
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_db_instance.main.master_user_secret[0].secret_arn]
  }
}

resource "aws_iam_role_policy" "read_db_secret" {
  name   = "read-db-secret"
  role   = aws_iam_role.app.id
  policy = data.aws_iam_policy_document.read_db_secret.json
}

resource "aws_iam_instance_profile" "app" {
  name = "${var.name}-app"
  role = aws_iam_role.app.name
}

resource "aws_launch_template" "app" {
  name_prefix   = "${var.name}-"
  image_id      = data.aws_ssm_parameter.al2023.value
  instance_type = var.instance_type

  iam_instance_profile {
    arn = aws_iam_instance_profile.app.arn
  }
  vpc_security_group_ids = [aws_security_group.app.id]

  # IMDSv2 だけを使う（トークンのない古い呼び出し方を断る）
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_size = 8
      volume_type = "gp3"
      encrypted   = true
    }
  }

  user_data = base64encode(templatefile("${path.module}/user_data.sh.tftpl", {
    app_b64    = filebase64("${path.module}/../../app/app.py")
    secret_arn = aws_db_instance.main.master_user_secret[0].secret_arn
    db_host    = aws_db_instance.main.address
  }))

  tag_specifications {
    resource_type = "instance"
    tags          = { Name = "${var.name}-app", project = "uitho-cloud", lesson = "02-tier" }
  }
  tag_specifications {
    resource_type = "volume"
    tags          = { project = "uitho-cloud", lesson = "02-tier" }
  }
}

resource "aws_autoscaling_group" "app" {
  name                      = "${var.name}-app"
  vpc_zone_identifier       = aws_subnet.app[*].id
  min_size                  = var.asg.min
  desired_capacity          = var.asg.desired
  max_size                  = var.asg.max
  target_group_arns         = [aws_lb_target_group.app.arn]
  health_check_type         = "ELB" # ロードバランサーのヘルスチェックで落ちたら、入れ替える
  health_check_grace_period = 180

  launch_template {
    id      = aws_launch_template.app.id
    version = aws_launch_template.app.latest_version
  }

  # 起動テンプレートを変えたら、少しずつ入れ替える
  instance_refresh {
    strategy = "Rolling"
    preferences {
      min_healthy_percentage = 50
    }
  }

  tag {
    key                 = "project"
    value               = "uitho-cloud"
    propagate_at_launch = true
  }

  # 台数は、予定とスケーリングのポリシーが変える。Terraform が毎回元に戻さないようにする
  lifecycle {
    ignore_changes = [desired_capacity]
  }
}

# 夕方の山の前に、ゾーンが止まっても山を受けられる台数（ゾーンごとに peak_per_az 台）にしておく
resource "aws_autoscaling_schedule" "evening_up" {
  scheduled_action_name  = "evening-peak"
  autoscaling_group_name = aws_autoscaling_group.app.name
  recurrence             = "30 16 * * *"
  time_zone              = "Asia/Tokyo"
  min_size               = var.peak_per_az * length(var.azs)
  desired_capacity       = var.peak_per_az * length(var.azs)
  max_size               = var.asg.max
}

resource "aws_autoscaling_schedule" "evening_down" {
  scheduled_action_name  = "after-peak"
  autoscaling_group_name = aws_autoscaling_group.app.name
  recurrence             = "30 20 * * *"
  time_zone              = "Asia/Tokyo"
  min_size               = var.asg.min
  desired_capacity       = var.asg.min
  max_size               = var.asg.max
}

# 1台あたりのリクエスト数を目安に、台数を増減する（夕方の注文の山）
resource "aws_autoscaling_policy" "requests" {
  name                   = "requests-per-target"
  autoscaling_group_name = aws_autoscaling_group.app.name
  policy_type            = "TargetTrackingScaling"
  target_tracking_configuration {
    predefined_metric_specification {
      predefined_metric_type = "ALBRequestCountPerTarget"
      resource_label         = "${aws_lb.main.arn_suffix}/${aws_lb_target_group.app.arn_suffix}"
    }
    target_value = 600 # 1台が1分に受けるリクエスト数の目安（01 の負荷試験の結果から）
  }
}
