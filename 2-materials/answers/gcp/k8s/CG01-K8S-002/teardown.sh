#!/usr/bin/env bash
# シフトくん：10章で作ったものを消す（CG01-K8S-002）
set -uo pipefail
P=$(gcloud config get-value project)
R=asia-northeast1
SUF=${P##*-}; SUF=${SUF: -6}

# 1. 先に Gateway を消す（クラスタを先に消すと、ロードバランサが残ることがある）
kubectl delete -f gateway.yaml --ignore-not-found --wait=true
# 2. クラスタ
gcloud container clusters delete uitho-shift --region=$R --quiet
# 3. テナントのバケット（権限はバケットと一緒に消える）
for T in $(awk '/^  - id:/ {print $3}' ../data/tenants.yml); do
  gcloud storage rm -r gs://uitho-shift-$T-$SUF --quiet
done
# 4. イメージの置き場所
gcloud artifacts repositories delete uitho-shift --location=$R --quiet
# 5. 残っていないか
gcloud compute forwarding-rules list --filter="name~gkegw" --format="value(name)"
gcloud compute network-endpoint-groups list --format="value(name)" | grep -c tenant || true
