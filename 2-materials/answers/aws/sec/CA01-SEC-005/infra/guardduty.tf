# 怪しい動きを見つける。CloudTrail の管理イベント・VPC フローログ・DNS の記録を、
# GuardDuty が自分で読む（証跡やフローログを作らなくてよい）
resource "aws_guardduty_detector" "main" {
  enable = true
  # 同じ検出結果の「更新」を送る間隔。新しい検出結果は、すぐに送られる
  finding_publishing_frequency = "FIFTEEN_MINUTES"
}
