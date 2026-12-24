# 枠と予約を1つの表に置く（pk・sk の形は src/app.py の説明を見る）
resource "aws_dynamodb_table" "main" {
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

  # 前の日の状態まで戻せるように（RFP：RPO 1日）。35日までのどの時点にも戻せる
  point_in_time_recovery {
    enabled = true
  }

  server_side_encryption {
    enabled = true
  }
}
