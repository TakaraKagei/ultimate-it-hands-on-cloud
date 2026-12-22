variable "name" {
  type    = string
  default = "uitho-maruyama"
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "azs" {
  type        = list(string)
  description = "使うアベイラビリティーゾーン（R3：1つのゾーンが止まっても続ける）"
  default     = ["ap-northeast-1a", "ap-northeast-1c"]

  validation {
    condition     = length(var.azs) >= 2
    error_message = "R3 のため、2つ以上のゾーンを使ってください。"
  }
}

variable "instance_type" {
  type    = string
  default = "t4g.micro"
}

variable "asg" {
  type = object({ min = number, desired = number, max = number })
  default = {
    min     = 2
    desired = 2
    max     = 6
  }

  validation {
    condition     = var.asg.min >= 2 && var.asg.min <= var.asg.desired && var.asg.desired <= var.asg.max
    error_message = "min は2以上（ゾーンごとに1台）、min ≤ desired ≤ max にしてください。"
  }
}

variable "peak_per_az" {
  type        = number
  description = "夕方の山のときの、1つのゾーンの台数（01 の capacity.py の結果）"
  default     = 2
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "db_multi_az" {
  type        = bool
  description = "R3：データベースも、ゾーンが止まったら別のゾーンに切り替える"
  default     = true
}

variable "deletion_protection" {
  type        = bool
  description = "本番では true。練習では、その日のうちに消すために false"
  default     = false
}
