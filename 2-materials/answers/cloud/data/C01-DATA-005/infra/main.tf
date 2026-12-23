# 分析担当（会員番号なし）のロール。見てよい表と、その表のファイルの場所だけを許す
# Lake Formation を使わず、IAM だけで「表ごと」に分ける（行・列ごとは、IAM ではできない）
variable "suffix" {
  description = "03で使った SUFFIX"
  type        = string
}

locals {
  bucket    = "uitho-sakura-lake-${var.suffix}"
  database  = "uitho_sakura"
  workgroup = "uitho-sakura-analysts"
  # 分析担当に見せる表と、そのファイルの場所
  tables = {
    sales_pseudo  = "curated/sales_pseudo/"
    daily_summary = "curated/daily_summary/"
    stores        = "raw/master/stores/"
    books         = "raw/master/books/"
  }
}

data "aws_caller_identity" "me" {}
data "aws_region" "here" {}

locals {
  arn_prefix = "${data.aws_region.here.region}:${data.aws_caller_identity.me.account_id}"
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${data.aws_caller_identity.me.account_id}:root"] # 本番では、分析担当のグループ（IAM Identity Center）に
    }
  }
}

resource "aws_iam_role" "analyst" {
  name                 = "uitho-sakura-analyst"
  assume_role_policy   = data.aws_iam_policy_document.assume.json
  max_session_duration = 3600
}

data "aws_iam_policy_document" "analyst" {
  statement {
    sid = "QueryInAnalystsWorkgroupOnly"
    actions = ["athena:StartQueryExecution", "athena:GetQueryExecution", "athena:GetQueryResults",
    "athena:StopQueryExecution", "athena:GetWorkGroup"]
    resources = ["arn:aws:athena:${local.arn_prefix}:workgroup/${local.workgroup}"]
  }
  statement {
    sid     = "SeeAllowedTablesOnly"
    actions = ["glue:GetDatabase", "glue:GetTable", "glue:GetTables", "glue:GetPartitions", "glue:BatchGetPartition"]
    resources = concat(
      ["arn:aws:glue:${local.arn_prefix}:catalog", "arn:aws:glue:${local.arn_prefix}:database/${local.database}"],
      [for t in keys(local.tables) : "arn:aws:glue:${local.arn_prefix}:table/${local.database}/${t}"]
    )
  }
  statement {
    sid       = "ListLake"
    actions   = ["s3:ListBucket", "s3:GetBucketLocation"]
    resources = ["arn:aws:s3:::${local.bucket}"]
  }
  statement {
    sid       = "ReadAllowedFilesOnly"
    actions   = ["s3:GetObject"]
    resources = [for p in values(local.tables) : "arn:aws:s3:::${local.bucket}/${p}*"]
  }
  statement {
    sid       = "QueryResults"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:AbortMultipartUpload"]
    resources = ["arn:aws:s3:::${local.bucket}/athena-results/*"]
  }
}

resource "aws_iam_role_policy" "analyst" {
  role   = aws_iam_role.analyst.id
  policy = data.aws_iam_policy_document.analyst.json
}

output "role_arn" {
  value = aws_iam_role.analyst.arn
}
