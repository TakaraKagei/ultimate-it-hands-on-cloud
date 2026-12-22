data "aws_caller_identity" "current" {}

# 03 で作ったものを、名前で探す（ARN を書き写さない）
data "aws_ecr_repository" "api" {
  name = var.name
}

data "aws_iam_role" "execution" {
  name = "${var.name}-execution"
}

data "aws_iam_role" "task" {
  name = "${var.name}-task"
}

# GitHub の OIDC を「信頼できる発行元」として登録する（アカウントに1つ）
resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

locals {
  subject     = "repo:${var.github_owner}@${var.github_owner_id}/${var.github_repo}@${var.github_repo_id}:ref:refs/heads/${var.branch}"
  account     = data.aws_caller_identity.current.account_id
  service_arn = "arn:aws:ecs:ap-northeast-1:${local.account}:service/${var.name}/${var.name}"
}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      values   = [local.subject]
    }
  }
}

resource "aws_iam_role" "release" {
  name                 = "${var.name}-release"
  assume_role_policy   = data.aws_iam_policy_document.trust.json
  max_session_duration = 3600
}

data "aws_iam_policy_document" "release" {
  # ECR へのログイン（リソースを指定できない操作）
  statement {
    sid       = "EcrLogin"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
  # このリポジトリにだけ、イメージを置く・調べる
  statement {
    sid = "EcrPush"
    actions = [
      "ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart",
      "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:DescribeImages",
      "ecr:DescribeRepositories",
    ]
    resources = [data.aws_ecr_repository.api.arn]
  }
  # タスク定義の読み取りと登録（リソースを指定できない操作）
  statement {
    sid       = "TaskDefinition"
    actions   = ["ecs:DescribeTaskDefinition", "ecs:RegisterTaskDefinition"]
    resources = ["*"]
  }
  # 登録するタスク定義に、印（タグ）を付ける。登録のときだけ許す
  statement {
    sid       = "TagOnRegister"
    actions   = ["ecs:TagResource"]
    resources = ["*"]
    condition {
      test     = "StringEquals"
      variable = "ecs:CreateAction"
      values   = ["RegisterTaskDefinition"]
    }
  }
  # このサービスだけを更新する
  statement {
    sid       = "Service"
    actions   = ["ecs:UpdateService", "ecs:DescribeServices"]
    resources = [local.service_arn]
  }
  # タスク定義に書く2つのロールを、ECS に渡すことだけを許す
  statement {
    sid       = "PassRoles"
    actions   = ["iam:PassRole"]
    resources = [data.aws_iam_role.execution.arn, data.aws_iam_role.task.arn]
    condition {
      test     = "StringEquals"
      variable = "iam:PassedToService"
      values   = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role_policy" "release" {
  name   = "release-checkin"
  role   = aws_iam_role.release.id
  policy = data.aws_iam_policy_document.release.json
}
