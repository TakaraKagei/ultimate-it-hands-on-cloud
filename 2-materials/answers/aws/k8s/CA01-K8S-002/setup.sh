#!/usr/bin/env bash
# シフトくんを EKS Auto Mode に作る（CA01-K8S-002）。
# 使い方：SUFFIX=自分で決めた6文字 TFSTATE=状態を置くバケット bash setup.sh
# 費用：クラスタ（$0.10/時間）・ノード・NAT ゲートウェイ・ALB で、1時間あたり約$0.35。終わったら teardown.sh で消す。
set -euo pipefail
cd "$(dirname "$0")"
: "${SUFFIX:?SUFFIX（バケットの名前に付ける6文字）を決めよう}"
: "${TFSTATE:?TFSTATE（Terraform の状態を置くバケット）を指定しよう}"
export AWS_REGION=ap-northeast-1
TAG=${TAG:-v1}

# 1. VPC・EKS・ECR・テナントごとのバケットとロール（Terraform）
terraform -chdir=infra init -input=false -backend-config="bucket=$TFSTATE" >/dev/null
terraform -chdir=infra apply -input=false -auto-approve -var "suffix=$SUFFIX"
REPO=$(terraform -chdir=infra output -raw repository_url)
CLUSTER=$(terraform -chdir=infra output -raw cluster_name)
aws eks update-kubeconfig --name "$CLUSTER" --alias uitho-shift >/dev/null

# 2. API のイメージ（ノードは x86_64 なので linux/amd64 で作る）
if ! aws ecr describe-images --repository-name uitho-shift --image-ids imageTag=$TAG >/dev/null 2>&1; then
  aws ecr get-login-password | docker login --username AWS --password-stdin "${REPO%%/*}"
  docker buildx build --platform linux/amd64 --provenance=false -t "$REPO:$TAG" --push ../app
fi

# 3. ALB の設定と、NetworkPolicy を効かせる設定
kubectl apply -f ingress-class.yaml

# 4. テナントごとの名前空間・上限・通信の決まり・API（01 の render.py）と、入口（Ingress）
mkdir -p out
python ../01-requirements/render.py ../data/tenants.yml "$REPO:$TAG" "$SUFFIX" out/tenants
kubectl apply -R -f out/tenants
python ingress.py ../data/tenants.yml > out/ingress.yaml
kubectl apply -f out/ingress.yaml

kubectl get pods -A -l app=api
echo "ALB のアドレス（できるまで数分）：kubectl get ingress -A"
