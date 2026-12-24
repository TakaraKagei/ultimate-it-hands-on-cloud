#!/usr/bin/env bash
# CA01-ML-002 で作ったものを消す（03・04 を続けてやるなら、まだ消さない）
set -uo pipefail
export AWS_REGION=ap-northeast-1
N=uitho-komorebi
B=${BUCKET:?BUCKET にバケットの名前を入れる}
for arn in $(aws sagemaker list-model-packages --model-package-group-name $N-demand --query 'ModelPackageSummaryList[].ModelPackageArn' --output text 2>/dev/null); do
  aws sagemaker delete-model-package --model-package-name "$arn"
done
aws sagemaker delete-model-package-group --model-package-group-name $N-demand
aws s3 rm "s3://$B" --recursive --only-show-errors && aws s3api delete-bucket --bucket "$B"
aws ecr delete-repository --repository-name $N --force >/dev/null
aws iam delete-role-policy --role-name $N-sagemaker --policy-name $N-run
aws iam delete-role --role-name $N-sagemaker
# 処理ジョブの記録は消せない（料金はかからない）。CloudWatch Logs のログは残る
echo "残り：$(aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=uitho-cloud --query 'length(ResourceTagMappingList)' --output text) 個（タグ project=uitho-cloud）"
