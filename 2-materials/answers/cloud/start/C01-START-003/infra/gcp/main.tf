# ラベルが付くことを確かめるための、費用のかからないリソース（メッセージを送らなければ無料）
resource "google_pubsub_topic" "hello" {
  name = "uitho-hello"
}
