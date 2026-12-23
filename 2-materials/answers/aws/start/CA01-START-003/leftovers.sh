#!/bin/sh
# 練習で作ったもの（印の付いたもの）が残っていないかを探す。読むだけ。
#
#   ./leftovers.sh

# リージョンごとに探す。どのリージョンにも属さないもの（予算・CloudFront など）は us-east-1 に出る
for region in ap-northeast-1 us-east-1; do
  echo "== AWS（$region）：タグ project=uitho-cloud が付いたもの"
  aws resourcegroupstaggingapi get-resources --region "$region" \
    --tag-filters Key=project,Values=uitho-cloud \
    --query 'ResourceTagMappingList[].ResourceARN' --output text
done
