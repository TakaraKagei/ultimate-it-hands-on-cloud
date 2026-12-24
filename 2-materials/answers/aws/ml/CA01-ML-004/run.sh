#!/usr/bin/env bash
# こもれび珈琲 需要予測：学び直しのパイプライン（SageMaker Pipelines）を作って動かす（CA01-ML-004）
# 使い方：cd aws/08-ml/04-pipeline && BUCKET=... TAG=... bash run.sh [合格の線]
#   1. pipeline.json の BUCKET・ROLE_ARN・IMAGE_URI を、自分の値に置き換える
#   2. パイプラインを作る（あれば定義を更新する）
#   3. 1月の実際の数を足したデータで、学び直しを1回動かし、結果を出す
set -euo pipefail

export AWS_REGION=ap-northeast-1
ACCT=$(aws sts get-caller-identity --query Account --output text)
N=uitho-komorebi
B=${BUCKET:?BUCKET に02のバケットの名前を入れる}
TAG=${TAG:?TAG に、Docker 形式で上げたイメージのタグを入れる}
ROLE=arn:aws:iam::$ACCT:role/$N-sagemaker
IMG=$ACCT.dkr.ecr.$AWS_REGION.amazonaws.com/$N:$TAG
MAX_WAPE=${1:-16.8}
TAGS='[{"Key":"project","Value":"uitho-cloud"},{"Key":"lesson","Value":"08-ml"}]'

# 1. パイプラインは、02のロールで動く。ジョブを作る・版を登録する・自分自身を渡す権限を足す
#    （登録のステップは、グループがあっても CreateModelPackageGroup を呼ぶ）
cat > /tmp/$N-pipeline-policy.json <<JSON
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["sagemaker:CreateProcessingJob","sagemaker:DescribeProcessingJob","sagemaker:StopProcessingJob","sagemaker:AddTags"],
  "Resource":"arn:aws:sagemaker:$AWS_REGION:$ACCT:processing-job/*"},
 {"Effect":"Allow","Action":["sagemaker:CreateModelPackage","sagemaker:DescribeModelPackage","sagemaker:CreateModelPackageGroup","sagemaker:DescribeModelPackageGroup","sagemaker:AddTags"],
  "Resource":["arn:aws:sagemaker:$AWS_REGION:$ACCT:model-package/$N-demand/*","arn:aws:sagemaker:$AWS_REGION:$ACCT:model-package-group/$N-demand"]},
 {"Effect":"Allow","Action":"iam:PassRole","Resource":"$ROLE","Condition":{"StringEquals":{"iam:PassedToService":"sagemaker.amazonaws.com"}}}]}
JSON
aws iam put-role-policy --role-name $N-sagemaker --policy-name $N-pipeline \
  --policy-document file:///tmp/$N-pipeline-policy.json
rm -f /tmp/$N-pipeline-policy.json

# 2. 1月の実際の数を足したデータ（見出しの行は1回だけ）
{ cat ../data/sales_daily.csv; tail -n +2 ../data/new_2026_01.csv; } > sales_2026_01.csv
aws s3 cp sales_2026_01.csv "s3://$B/data-2026-01/sales_daily.csv" --only-show-errors

# 3. パイプラインの定義を置き換えて、作る（あれば更新する）
sed -e "s#BUCKET#$B#g" -e "s#ROLE_ARN#$ROLE#g" -e "s#IMAGE_URI#$IMG#g" pipeline.json > pipeline.rendered.json
if aws sagemaker describe-pipeline --pipeline-name $N-retrain >/dev/null 2>&1; then
  aws sagemaker update-pipeline --pipeline-name $N-retrain --role-arn "$ROLE" \
    --pipeline-definition file://pipeline.rendered.json >/dev/null
else
  sleep 15   # 足したばかりの権限が効くまで
  aws sagemaker create-pipeline --pipeline-name $N-retrain --role-arn "$ROLE" \
    --pipeline-definition file://pipeline.rendered.json --tags "$TAGS" >/dev/null
fi

# 4. 動かして、終わるまで待つ。28日の評価が 1月4日〜31日になるよう、cutoff は 2026-01-03
E=$(aws sagemaker start-pipeline-execution --pipeline-name $N-retrain \
  --pipeline-parameters "[{\"Name\":\"Cutoff\",\"Value\":\"2026-01-03\"},{\"Name\":\"MaxWape\",\"Value\":\"$MAX_WAPE\"}]" \
  --query PipelineExecutionArn --output text)
echo "学び直しを待っています（約3分）"
while :; do
  st=$(aws sagemaker describe-pipeline-execution --pipeline-execution-arn "$E" --query PipelineExecutionStatus --output text)
  case $st in Executing|Stopping) sleep 20 ;; *) break ;; esac
done
echo "結果：$st"
aws sagemaker list-pipeline-execution-steps --pipeline-execution-arn "$E" \
  --query 'PipelineExecutionSteps[].[StepName,StepStatus,FailureReason]' --output text
aws s3 cp "s3://$B/pipeline/${E##*/}/evaluation/evaluation.json" - 2>/dev/null; echo
aws sagemaker list-model-packages --model-package-group-name $N-demand \
  --query 'ModelPackageSummaryList[].[ModelPackageVersion,ModelApprovalStatus]' --output text
