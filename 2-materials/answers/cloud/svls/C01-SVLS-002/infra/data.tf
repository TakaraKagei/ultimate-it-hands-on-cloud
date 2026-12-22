resource "aws_dynamodb_table" "entry" {
  name         = var.name
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "pk"
  range_key    = "sk"

  attribute {
    name = "pk"
    type = "S"
  }
  attribute {
    name = "sk"
    type = "S"
  }

  # 大会の90日後に消す（R6）
  ttl {
    attribute_name = "expires_at"
    enabled        = true
  }

  point_in_time_recovery {
    enabled = true
  }
}

# 種目ごとの定員と、申し込み数の項目
resource "aws_dynamodb_table_item" "counter" {
  for_each   = var.capacity
  table_name = aws_dynamodb_table.entry.name
  hash_key   = aws_dynamodb_table.entry.hash_key
  range_key  = aws_dynamodb_table.entry.range_key

  item = jsonencode({
    pk       = { S = "RACE#${var.race_id}" }
    sk       = { S = "CAT#${each.key}" }
    capacity = { N = tostring(each.value) }
    entered  = { N = "0" }
  })

  # entered はアプリが増やす。Terraform が 0 に戻さないように、作った後は触らない
  lifecycle {
    ignore_changes = [item]
  }
}
