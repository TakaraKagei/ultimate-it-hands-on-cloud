#!/bin/sh
# 練習で作ったもの（印の付いたもの）が残っていないかを、両方のクラウドで探す。読むだけ。
#
#   PROJECT_ID=練習用プロジェクトのID ./leftovers.sh

# AWS は、リージョンごとに探す。どのリージョンにも属さないもの（予算・CloudFront など）は us-east-1 に出る
for region in ap-northeast-1 us-east-1; do
  echo "== AWS（$region）：タグ project=uitho-cloud が付いたもの"
  aws resourcegroupstaggingapi get-resources --region "$region" \
    --tag-filters Key=project,Values=uitho-cloud \
    --query 'ResourceTagMappingList[].ResourceARN' --output text
done

echo "== Google Cloud：ラベル project=uitho-cloud が付いたもの"
gcloud asset search-all-resources --scope="projects/$PROJECT_ID" \
  --query="labels.project=uitho-cloud" \
  --format="table(assetType,displayName)"
