#!/bin/sh
# 練習で作ったもの（印の付いたもの）が残っていないかを探す。読むだけ。
#
#   PROJECT_ID=練習用プロジェクトのID ./leftovers.sh

echo "== Google Cloud：ラベル project=uitho-cloud が付いたもの"
gcloud asset search-all-resources --scope="projects/$PROJECT_ID" \
  --query="labels.project=uitho-cloud" \
  --format="table(assetType,displayName)"
