# project=uitho-cloud のタグが付いたものを、1つの一覧で見られるようにする（費用はかからない）
resource "aws_resourcegroups_group" "uitho" {
  name = "uitho-cloud"

  resource_query {
    query = jsonencode({
      ResourceTypeFilters = ["AWS::AllSupported"]
      TagFilters          = [{ Key = "project", Values = ["uitho-cloud"] }]
    })
  }
}
