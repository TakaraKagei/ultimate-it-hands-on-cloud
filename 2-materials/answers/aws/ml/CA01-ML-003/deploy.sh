#!/usr/bin/env bash
# こもれび珈琲 需要予測：承認した版を、サーバーレス推論で呼べるようにする（CA01-ML-003）
# 使い方：cd aws/08-ml/03-serverless && bash deploy.sh
# 承認（Approved）した版のうち、いちばん新しいものを使う。同じ版なら何もしない。
set -euo pipefail

export AWS_REGION=ap-northeast-1
ACCT=$(aws sts get-caller-identity --query Account --output text)
N=uitho-komorebi
ROLE=arn:aws:iam::$ACCT:role/$N-sagemaker
MEMORY=${MEMORY:-2048}        # MB。モデル（約0.4MB）と pandas・scikit-learn が入る大きさ
CONCURRENCY=${CONCURRENCY:-2} # 同時に動く数の上限。アカウント全体の上限（10）を使い切らない
TAGS='[{"Key":"project","Value":"uitho-cloud"},{"Key":"lesson","Value":"08-ml"}]'

# 1. 承認した版を探す。承認していない版は使わない
PKG=$(aws sagemaker list-model-packages --model-package-group-name $N-demand \
  --model-approval-status Approved --sort-by CreationTime --sort-order Descending \
  --max-results 1 --query 'ModelPackageSummaryList[0].ModelPackageArn' --output text)
[ "$PKG" != None ] || { echo "承認した版がありません（02で承認する）"; exit 1; }
V=${PKG##*/}
echo "使う版：$V"

# 2. モデルとエンドポイントの設定は、版ごとに新しく作る（設定は作ったあと変えられない）
aws sagemaker describe-model --model-name $N-v$V >/dev/null 2>&1 ||
  aws sagemaker create-model --model-name $N-v$V --execution-role-arn "$ROLE" \
    --primary-container "{\"ModelPackageName\":\"$PKG\"}" --tags "$TAGS" >/dev/null
CFG=$N-sl-v$V-m$MEMORY
aws sagemaker describe-endpoint-config --endpoint-config-name $CFG >/dev/null 2>&1 ||
  aws sagemaker create-endpoint-config --endpoint-config-name $CFG --tags "$TAGS" --production-variants "[{
    \"VariantName\":\"main\",\"ModelName\":\"$N-v$V\",
    \"ServerlessConfig\":{\"MemorySizeInMB\":$MEMORY,\"MaxConcurrency\":$CONCURRENCY}}]" >/dev/null

# 3. エンドポイントを作る。あれば、新しい設定に切り替える（切り替わるまで古い版が答える）
now=$(aws sagemaker describe-endpoint --endpoint-name $N --query EndpointConfigName --output text 2>/dev/null || echo none)
if [ "$now" = none ]; then
  aws sagemaker create-endpoint --endpoint-name $N --endpoint-config-name $CFG --tags "$TAGS" >/dev/null
elif [ "$now" != "$CFG" ]; then
  aws sagemaker update-endpoint --endpoint-name $N --endpoint-config-name $CFG >/dev/null
else
  echo "すでに $CFG で動いています"; exit 0
fi
echo "使えるようになるまで待っています（数分かかる）"
aws sagemaker wait endpoint-in-service --endpoint-name $N ||
  { aws sagemaker describe-endpoint --endpoint-name $N --query FailureReason --output text; exit 1; }
aws sagemaker describe-endpoint --endpoint-name $N --query '[EndpointStatus,EndpointConfigName]' --output text
