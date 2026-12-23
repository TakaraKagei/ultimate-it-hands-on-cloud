# データレイクのバケット。raw/ は届いたまま、curated/ は分析しやすい形、athena-results/ はクエリの結果
resource "aws_s3_bucket" "lake" {
  bucket        = "${var.name}-lake-${var.suffix}"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    id     = "expire-query-results"
    status = "Enabled"
    filter { prefix = "athena-results/" }
    expiration { days = 7 }
  }
  rule {
    id     = "abort-multipart"
    status = "Enabled"
    filter {}
    abort_incomplete_multipart_upload { days_after_initiation = 1 }
  }
}

resource "aws_glue_catalog_database" "sakura" {
  name        = replace(var.name, "-", "_")
  description = "さくら書店の売上（06章）"
}

locals {
  raw = "s3://${aws_s3_bucket.lake.id}/raw"
  sales_columns = [
    { name = "sale_id", type = "string" },
    { name = "sold_at", type = "string" }, # 2026-03-01T10:06:44+09:00。読むときに from_iso8601_timestamp で変換
    { name = "store_id", type = "string" },
    { name = "register_no", type = "int" },
    { name = "isbn", type = "string" },
    { name = "genre", type = "string" },
    { name = "quantity", type = "int" },
    { name = "unit_price", type = "int" },
    { name = "discount", type = "int" },
    { name = "amount", type = "int" },
    { name = "payment", type = "string" },
    { name = "member_id", type = "string" },
  ]
}

# 届いたままの CSV。パーティション（dt）は、パーティション射影で計算する（登録の手間がない）
resource "aws_glue_catalog_table" "raw_sales" {
  database_name = aws_glue_catalog_database.sakura.name
  name          = "raw_sales"
  table_type    = "EXTERNAL_TABLE"
  parameters = {
    "classification"              = "csv"
    "skip.header.line.count"      = "1"
    "projection.enabled"          = "true"
    "projection.dt.type"          = "date"
    "projection.dt.format"        = "yyyy-MM-dd"
    "projection.dt.range"         = "2021-01-01,NOW"
    "projection.dt.interval"      = "1"
    "projection.dt.interval.unit" = "DAYS"
    "storage.location.template"   = "${local.raw}/sales/dt=$${dt}/"
  }
  partition_keys {
    name = "dt"
    type = "string"
  }
  storage_descriptor {
    location      = "${local.raw}/sales/"
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"
    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.serde2.lazy.LazySimpleSerDe"
      parameters            = { "field.delim" = "," }
    }
    dynamic "columns" {
      for_each = local.sales_columns
      content {
        name = columns.value.name
        type = columns.value.type
      }
    }
  }
}

# 店と本の一覧（小さいので、パーティションなし）
resource "aws_glue_catalog_table" "master" {
  for_each = {
    stores = [["store_id", "string"], ["name", "string"], ["prefecture", "string"], ["size", "string"], ["registers", "int"]]
    books  = [["isbn", "string"], ["genre", "string"], ["list_price", "int"]]
  }
  database_name = aws_glue_catalog_database.sakura.name
  name          = each.key
  table_type    = "EXTERNAL_TABLE"
  parameters    = { "classification" = "csv", "skip.header.line.count" = "1" }
  storage_descriptor {
    location      = "${local.raw}/master/${each.key}/"
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"
    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.serde2.lazy.LazySimpleSerDe"
      parameters            = { "field.delim" = "," }
    }
    dynamic "columns" {
      for_each = each.value
      content {
        name = columns.value[0]
        type = columns.value[1]
      }
    }
  }
}

# クエリを流す場所。結果の置き場所と暗号化を固定し、1回に読める量に上限を付ける
resource "aws_athena_workgroup" "analysts" {
  name          = "${var.name}-analysts"
  force_destroy = true
  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query     = var.bytes_scanned_cutoff
    engine_version {
      selected_engine_version = "Athena engine version 3"
    }
    result_configuration {
      output_location = "s3://${aws_s3_bucket.lake.id}/athena-results/"
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}

# データを加工する係（CTAS）のワークグループ。保存先（external_location）を指定したいので、設定を強制しない
# 強制するワークグループでは、external_location 付きの CTAS は断られる
resource "aws_athena_workgroup" "etl" {
  name          = "${var.name}-etl"
  force_destroy = true
  configuration {
    enforce_workgroup_configuration    = false
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query     = 10 * var.bytes_scanned_cutoff
    engine_version {
      selected_engine_version = "Athena engine version 3"
    }
    result_configuration {
      output_location = "s3://${aws_s3_bucket.lake.id}/athena-results/etl/"
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}

output "bucket" {
  value = aws_s3_bucket.lake.id
}

output "database" {
  value = aws_glue_catalog_database.sakura.name
}

output "workgroup" {
  value = aws_athena_workgroup.analysts.name
}

output "etl_workgroup" {
  value = aws_athena_workgroup.etl.name
}
