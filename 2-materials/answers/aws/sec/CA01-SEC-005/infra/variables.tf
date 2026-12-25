variable "name" {
  type    = string
  default = "uitho-aoba"
}

variable "alert_min_severity" {
  description = "すぐに知らせる GuardDuty の重大度（7 以上が High と Critical）"
  type        = number
  default     = 7
}

variable "recorded_types" {
  description = "Config で記録する種類。費用を抑えるため、守りたいものだけにする"
  type        = list(string)
  default     = ["AWS::S3::Bucket", "AWS::EC2::SecurityGroup"]
}
