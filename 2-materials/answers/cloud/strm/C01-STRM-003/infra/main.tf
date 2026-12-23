# センサーの値を受ける：Kinesis Data Streams → Data Firehose → S3（測った日・棟で分ける）→ Athena
locals {
  name     = "uitho-hinata"
  bucket   = "uitho-hinata-lake-${var.suffix}"
  database = "uitho_hinata"
}

data "aws_caller_identity" "me" {}

# ---- 受け口：Kinesis Data Streams ----
resource "aws_kinesis_stream" "readings" {
  name             = "${local.name}-readings"
  retention_period = 24 # 時間。読む側が止まっても、1日分は取り戻せる
  shard_count      = var.shard_count
  encryption_type  = "KMS"
  kms_key_id       = "alias/aws/kinesis"

  stream_mode_details {
    stream_mode = "PROVISIONED" # 量が少なく一定。オンデマンド（1時間ごとの基本料金）より安い
  }
}

# ---- 置き場所：S3 ----
resource "aws_s3_bucket" "lake" {
  bucket        = local.bucket
  force_destroy = true # 練習用。本番では付けない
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
    id     = "errors"
    status = "Enabled"
    filter {
      prefix = "errors/"
    }
    expiration {
      days = 30
    }
  }
  rule {
    id     = "athena-results"
    status = "Enabled"
    filter {
      prefix = "athena-results/"
    }
    expiration {
      days = 7
    }
  }
}

# ---- 運び役：Data Firehose ----
data "aws_iam_policy_document" "firehose_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["firehose.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "sts:ExternalId"
      values   = [data.aws_caller_identity.me.account_id]
    }
  }
}

resource "aws_iam_role" "firehose" {
  name               = "${local.name}-firehose"
  assume_role_policy = data.aws_iam_policy_document.firehose_assume.json
}

data "aws_iam_policy_document" "firehose" {
  statement {
    sid       = "ReadStream"
    actions   = ["kinesis:DescribeStream", "kinesis:GetShardIterator", "kinesis:GetRecords", "kinesis:ListShards"]
    resources = [aws_kinesis_stream.readings.arn]
  }
  statement {
    sid       = "WriteLake"
    actions   = ["s3:PutObject", "s3:AbortMultipartUpload", "s3:GetBucketLocation", "s3:ListBucket", "s3:ListBucketMultipartUploads"]
    resources = [aws_s3_bucket.lake.arn, "${aws_s3_bucket.lake.arn}/raw/*", "${aws_s3_bucket.lake.arn}/errors/*"]
  }
  statement {
    sid       = "Logs"
    actions   = ["logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.firehose.arn}:*"]
  }
}

resource "aws_iam_role_policy" "firehose" {
  role   = aws_iam_role.firehose.id
  policy = data.aws_iam_policy_document.firehose.json
}

resource "aws_cloudwatch_log_group" "firehose" {
  name              = "/aws/kinesisfirehose/${local.name}-to-s3"
  retention_in_days = 14
}

resource "aws_cloudwatch_log_stream" "firehose" {
  name           = "DestinationDelivery"
  log_group_name = aws_cloudwatch_log_group.firehose.name
}

resource "aws_kinesis_firehose_delivery_stream" "to_s3" {
  name        = "${local.name}-to-s3"
  destination = "extended_s3"

  kinesis_source_configuration {
    kinesis_stream_arn = aws_kinesis_stream.readings.arn
    role_arn           = aws_iam_role.firehose.arn
  }

  extended_s3_configuration {
    role_arn   = aws_iam_role.firehose.arn
    bucket_arn = aws_s3_bucket.lake.arn
    # 測った日（measured_at の先頭10文字＝日本時間の日付）と棟で分ける。届いた時刻ではない
    prefix              = "raw/readings/dt=!{partitionKeyFromQuery:dt}/house=!{partitionKeyFromQuery:house}/"
    error_output_prefix = "errors/!{firehose:error-output-type}/!{timestamp:yyyy-MM-dd}/"
    buffering_size      = 64  # MB
    buffering_interval  = 900 # 秒。知らせは04の検知役が出すので、S3 は15分ごとでよい。短いとファイル（1,000個ごとに料金）が増える
    compression_format  = "GZIP"

    dynamic_partitioning_configuration {
      enabled = true
    }

    processing_configuration {
      enabled = true
      processors {
        type = "MetadataExtraction"
        parameters {
          parameter_name  = "MetadataExtractionQuery"
          parameter_value = "{dt: .measured_at[0:10], house: .house_id}"
        }
        parameters {
          parameter_name  = "JsonParsingEngine"
          parameter_value = "JQ-1.6"
        }
      }
      processors {
        type = "AppendDelimiterToRecord" # 1件ずつ改行で区切る（Athena が1行1件で読める）
      }
    }

    cloudwatch_logging_options {
      enabled         = true
      log_group_name  = aws_cloudwatch_log_group.firehose.name
      log_stream_name = aws_cloudwatch_log_stream.firehose.name
    }
  }
}

# ---- 読む：Glue の表（パーティション射影）と Athena ----
resource "aws_glue_catalog_database" "hinata" {
  name = local.database
}

resource "aws_glue_catalog_table" "readings" {
  name          = "readings"
  database_name = aws_glue_catalog_database.hinata.name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"            = "json"
    "projection.enabled"        = "true"
    "projection.dt.type"        = "date"
    "projection.dt.format"      = "yyyy-MM-dd"
    "projection.dt.range"       = "2026-01-01,NOW+1DAYS" # 時計が進んだ機械の分も読めるよう、1日先まで
    "projection.house.type"     = "enum"
    "projection.house.values"   = join(",", [for i in range(1, 13) : format("H%02d", i)])
    "storage.location.template" = "s3://${local.bucket}/raw/readings/dt=$${dt}/house=$${house}/"
  }

  partition_keys {
    name = "dt"
    type = "string"
  }
  partition_keys {
    name = "house"
    type = "string"
  }

  storage_descriptor {
    location      = "s3://${local.bucket}/raw/readings/"
    input_format  = "org.apache.hadoop.mapred.TextInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.HiveIgnoreKeyTextOutputFormat"
    ser_de_info {
      serialization_library = "org.openx.data.jsonserde.JsonSerDe"
    }
    columns {
      name = "device_id"
      type = "string"
    }
    columns {
      name = "house_id"
      type = "string"
    }
    columns {
      name = "seq"
      type = "bigint"
    }
    columns {
      name = "measured_at"
      type = "string"
    }
    columns {
      name = "temp_c"
      type = "double"
    }
    columns {
      name = "humidity"
      type = "double"
    }
    columns {
      name = "co2_ppm"
      type = "int"
    }
    columns {
      name = "soil_moisture"
      type = "double"
    }
    columns {
      name = "battery_v"
      type = "double"
    }
  }
}

resource "aws_athena_workgroup" "hinata" {
  name          = "${local.name}-analysts"
  force_destroy = true
  configuration {
    enforce_workgroup_configuration    = true
    bytes_scanned_cutoff_per_query     = 1073741824 # 1GiB。うっかり全部読むのを止める
    publish_cloudwatch_metrics_enabled = true
    result_configuration {
      output_location = "s3://${local.bucket}/athena-results/"
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}

output "stream_name" {
  value = aws_kinesis_stream.readings.name
}

output "bucket" {
  value = aws_s3_bucket.lake.bucket
}
