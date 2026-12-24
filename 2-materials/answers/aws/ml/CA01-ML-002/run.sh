#!/usr/bin/env bash
# こもれび珈琲 需要予測：SageMaker で学習 → 登録 → 7日分のバッチ予測（CA01-ML-002）
# 使い方：cd aws/08-ml/02-sagemaker && bash run.sh
# 何度動かしても同じ結果になるように、「なければ作る」で書く。
set -euo pipefail

export AWS_REGION=ap-northeast-1
ACCT=$(aws sts get-caller-identity --query Account --output text)
N=uitho-komorebi
B=${BUCKET:?BUCKET にバケットの名前を入れる（例：uitho-komorebi-自分で決めた6文字）}
TAG=${TAG:-v1}                         # イメージのタグ。上書き禁止なので、作り直したら変える
REPO=$ACCT.dkr.ecr.$AWS_REGION.amazonaws.com/$N
IMG=$REPO:$TAG
ROLE=arn:aws:iam::$ACCT:role/$N-sagemaker
TYPE=ml.t3.medium                      # 処理ジョブで上限が0でないもの（最初に確かめた）
DAY=${DAY:-2026-01-01}                 # 予測する最初の日
TAGS='[{"Key":"project","Value":"uitho-cloud"},{"Key":"lesson","Value":"08-ml"}]'

# 0. 使うインスタンスの上限が0でないか（0なら、ジョブは作った瞬間に断られる）
# CLI は結果をページに分けて取り、--query をページごとにかける。[0] を付けるとページの数だけ None が出るので、
# 一致した値だけを取り出す
q=$(aws service-quotas list-service-quotas --service-code sagemaker \
  --query "Quotas[?QuotaName=='$TYPE for processing job usage'].Value" --output text | grep -Eo '[0-9.]+' | head -1)
[ "${q:-0}" != "" ] && [ "${q%.*}" -ge 1 ] || { echo "$TYPE の処理ジョブの上限が $q です。Service Quotas で引き上げを申請してください"; exit 1; }

# 1. データの置き場所（公開しない）
if ! aws s3api head-bucket --bucket "$B" >/dev/null 2>&1; then
  aws s3api create-bucket --bucket "$B" --create-bucket-configuration LocationConstraint=$AWS_REGION >/dev/null
  aws s3api put-public-access-block --bucket "$B" --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
  aws s3api put-bucket-tagging --bucket "$B" --tagging "{\"TagSet\":$TAGS}"
fi
aws s3 cp ../data/sales_daily.csv "s3://$B/data/sales_daily.csv" --only-show-errors

# 2. SageMaker が使うロール。このバケットとこのリポジトリだけ
if ! aws iam get-role --role-name $N-sagemaker >/dev/null 2>&1; then
  aws iam create-role --role-name $N-sagemaker --tags "$TAGS" --assume-role-policy-document "{
    \"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",
    \"Principal\":{\"Service\":\"sagemaker.amazonaws.com\"},\"Action\":\"sts:AssumeRole\",
    \"Condition\":{\"StringEquals\":{\"aws:SourceAccount\":\"$ACCT\"}}}]}" >/dev/null
  sleep 10   # 作ったばかりのロールが使えるようになるまで
fi
aws iam put-role-policy --role-name $N-sagemaker --policy-name $N-run --policy-document "{
  \"Version\":\"2012-10-17\",\"Statement\":[
  {\"Effect\":\"Allow\",\"Action\":[\"s3:GetObject\",\"s3:PutObject\"],\"Resource\":\"arn:aws:s3:::$B/*\"},
  {\"Effect\":\"Allow\",\"Action\":\"s3:ListBucket\",\"Resource\":\"arn:aws:s3:::$B\"},
  {\"Effect\":\"Allow\",\"Action\":[\"ecr:BatchGetImage\",\"ecr:GetDownloadUrlForLayer\"],\"Resource\":\"arn:aws:ecr:$AWS_REGION:$ACCT:repository/$N\"},
  {\"Effect\":\"Allow\",\"Action\":\"ecr:GetAuthorizationToken\",\"Resource\":\"*\"},
  {\"Effect\":\"Allow\",\"Action\":[\"logs:CreateLogGroup\",\"logs:CreateLogStream\",\"logs:PutLogEvents\",\"logs:DescribeLogStreams\"],\"Resource\":\"arn:aws:logs:$AWS_REGION:$ACCT:log-group:/aws/sagemaker/*\"}]}"

# 3. イメージ（学習・予測・推論で同じもの）。Mac（arm64）でも linux/amd64 で作る
#    SageMaker の推論（03）は OCI 形式のイメージを受け付けない。Docker 形式（oci-mediatypes=false）で上げる
aws ecr describe-repositories --repository-names $N >/dev/null 2>&1 ||
  aws ecr create-repository --repository-name $N --image-tag-mutability IMMUTABLE \
    --image-scanning-configuration scanOnPush=true --tags "$TAGS" >/dev/null
if ! aws ecr describe-images --repository-name $N --image-ids imageTag=$TAG >/dev/null 2>&1; then
  aws ecr get-login-password | docker login --username AWS --password-stdin "${REPO%/*}"
  docker buildx build --platform linux/amd64 --provenance=false \
    --output "type=image,name=$IMG,push=true,oci-mediatypes=false" image
fi

# 処理ジョブを1つ動かして、終わるまで待つ。引数：名前 コマンド 入力のJSON 出力のJSON
run_job() {
  local job=$N-$1-$(date +%Y%m%d-%H%M%S)
  aws sagemaker create-processing-job --processing-job-name "$job" --role-arn "$ROLE" \
    --app-specification "{\"ImageUri\":\"$IMG\",\"ContainerArguments\":[\"$2\"]}" \
    --processing-resources "{\"ClusterConfig\":{\"InstanceCount\":1,\"InstanceType\":\"$TYPE\",\"VolumeSizeInGB\":5}}" \
    --stopping-condition '{"MaxRuntimeInSeconds":1800}' \
    --processing-inputs "$3" --processing-output-config "{\"Outputs\":$4}" --tags "$TAGS" >/dev/null
  echo "$job を待っています"
  aws sagemaker wait processing-job-completed-or-stopped --processing-job-name "$job"
  local st
  st=$(aws sagemaker describe-processing-job --processing-job-name "$job" --query ProcessingJobStatus --output text)
  [ "$st" = Completed ] || { echo "$job: $st（CloudWatch Logs の /aws/sagemaker/ProcessingJobs を見る）"; exit 1; }
}
input()  { echo "{\"InputName\":\"$1\",\"S3Input\":{\"S3Uri\":\"$2\",\"LocalPath\":\"/opt/ml/processing/input/$1\",\"S3DataType\":\"S3Prefix\",\"S3InputMode\":\"File\"}}"; }
output() { echo "{\"OutputName\":\"$1\",\"S3Output\":{\"S3Uri\":\"$2\",\"LocalPath\":\"/opt/ml/processing/output/$1\",\"S3UploadMode\":\"EndOfJob\"}}"; }

# 4. 学習（12月3日までで評価し、全部で学び直す）
run_job train train "[$(input data s3://$B/data/)]" \
  "[$(output model s3://$B/models/$TAG/),$(output evaluation s3://$B/evaluation/$TAG/)]"
aws s3 cp "s3://$B/evaluation/$TAG/evaluation.json" -; echo

# 5. モデルを登録する。承認は、人が結果を見てから（PendingManualApproval）
aws sagemaker describe-model-package-group --model-package-group-name $N-demand >/dev/null 2>&1 ||
  aws sagemaker create-model-package-group --model-package-group-name $N-demand \
    --model-package-group-description "7日先までの需要予測" --tags "$TAGS" >/dev/null
aws sagemaker create-model-package --model-package-group-name $N-demand \
  --model-approval-status PendingManualApproval \
  --inference-specification "{\"Containers\":[{\"Image\":\"$IMG\",\"ModelDataUrl\":\"s3://$B/models/$TAG/model.tar.gz\"}],\"SupportedContentTypes\":[\"application/json\"],\"SupportedResponseMIMETypes\":[\"application/json\"]}" \
  --model-metrics "{\"ModelQuality\":{\"Statistics\":{\"ContentType\":\"application/json\",\"S3Uri\":\"s3://$B/evaluation/$TAG/evaluation.json\"}}}" \
  --customer-metadata-properties "{\"image_tag\":\"$TAG\"}" --query ModelPackageArn --output text

# 手元に pandas がなくてもよいように、同じイメージの中で Python を動かす
py() { docker run --rm --platform linux/amd64 -v "$(cd .. && pwd)":/w -w /w/02-sagemaker --entrypoint python "$IMG" "$@"; }

# 6. 7日分をまとめて予測する（入力は make_instances.py で作る。学習と同じ features.py を使う）
py image/make_instances.py ../data/sales_daily.csv ../data/forecast_0101.csv instances.jsonl keys.csv
aws s3 cp instances.jsonl "s3://$B/batch/$DAY/instances/instances.jsonl" --only-show-errors
run_job predict predict "[$(input model s3://$B/models/$TAG/model.tar.gz),$(input instances s3://$B/batch/$DAY/instances/)]" \
  "[$(output predictions s3://$B/batch/$DAY/predictions/)]"
aws s3 cp --recursive "s3://$B/batch/$DAY/predictions/" predictions/ --only-show-errors
py image/compare.py predictions keys.csv ../data/new_2026_01.csv   # 1月の実際の数と比べる
