provider "aws" {
  region = "ap-northeast-1"

  # 作るものすべてに、同じ印を付ける（片付けと費用の集計に使う）
  default_tags {
    tags = {
      project = "uitho-cloud"
      lesson  = "00-start"
    }
  }
}
