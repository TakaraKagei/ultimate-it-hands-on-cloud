#!/usr/bin/env bash
# CA01-K8S-002 で作ったものを、すべて消す。
# Ingress を先に消す：ALB は Kubernetes が作ったもので、Terraform は知らない。
# ALB とそのセキュリティグループが残っていると、VPC を消すところで失敗することがある。
set -euo pipefail
cd "$(dirname "$0")"
: "${SUFFIX:?SUFFIX を指定しよう}"
export AWS_REGION=ap-northeast-1

kubectl delete ingress -A --all --wait=true || true
for i in $(seq 1 30); do   # ALB が消えるのを待つ（最大5分）
  n=$(aws elbv2 describe-load-balancers --query "length(LoadBalancers[?starts_with(LoadBalancerName, 'k8s-uithoshift')])" --output text)
  [ "$n" = "0" ] && break
  sleep 10
done
terraform -chdir=infra destroy -input=false -auto-approve -var "suffix=$SUFFIX"
kubectl config delete-context uitho-shift >/dev/null 2>&1 || true
