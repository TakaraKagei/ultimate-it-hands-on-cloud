#!/usr/bin/env bash
# ほしぞら会計事務所 社内規程Q&A：S3 Vectors のベクトルバケットと索引を作る（CA01-GENAI-002）
# 使い方：cd aws/09-genai/02-bedrock && SUFFIX=自分で決めた6文字 bash setup.sh
set -euo pipefail

: "${SUFFIX:?SUFFIX に、自分で決めた英小文字と数字の6文字を入れる}"
export AWS_REGION=${AWS_REGION:-ap-northeast-1}
B=uitho-hoshizora-$SUFFIX
TAGS='{"project":"uitho-cloud","lesson":"09-genai"}'

# 1. ベクトルバケット（なければ作る）
if ! aws s3vectors get-vector-bucket --vector-bucket-name "$B" >/dev/null 2>&1; then
  aws s3vectors create-vector-bucket --vector-bucket-name "$B" --tags "$TAGS"
fi

# 2. 索引。Titan Text Embeddings V2 の 1024次元、cosine で比べる
#    本文（text）は、検索の絞り込みに使わないので、絞り込めない項目にする（入れられる量が増える）
if ! aws s3vectors get-index --vector-bucket-name "$B" --index-name rules >/dev/null 2>&1; then
  aws s3vectors create-index --vector-bucket-name "$B" --index-name rules \
    --data-type float32 --dimension 1024 --distance-metric cosine \
    --metadata-configuration '{"nonFilterableMetadataKeys":["text"]}' \
    --tags "$TAGS"
fi
aws s3vectors get-index --vector-bucket-name "$B" --index-name rules \
  --query 'index.{name:indexName,dimension:dimension,metric:distanceMetric}' --output table
echo "export VECTOR_BUCKET=$B"
