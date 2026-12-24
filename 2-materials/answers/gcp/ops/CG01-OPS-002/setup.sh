#!/usr/bin/env bash
# こだまEC の API と、見張る仕組みを作る（CG01-OPS-002）。
# 使い方：TFSTATE=状態を置くバケット bash setup.sh
set -euo pipefail
cd "$(dirname "$0")"
: "${TFSTATE:?TFSTATE（Terraform の状態を置くバケット）を指定しよう}"
P=$(gcloud config get-value project 2>/dev/null)
R=asia-northeast1
TAG=${TAG:-v1}

gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com \
  monitoring.googleapis.com logging.googleapis.com
gcloud artifacts repositories describe uitho-kodama --location=$R >/dev/null 2>&1 ||
  gcloud artifacts repositories create uitho-kodama --location=$R --repository-format=docker \
    --labels=project=uitho-cloud,lesson=11-ops
IMAGE=$R-docker.pkg.dev/${P}/uitho-kodama/api:${TAG}
gcloud artifacts docker images describe "$IMAGE" >/dev/null 2>&1 ||
  gcloud builds submit ../app --tag "$IMAGE"   # 手元の docker を使わずに、Cloud Build で作る

export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform -chdir=infra init -input=false -backend-config="bucket=$TFSTATE" >/dev/null
terraform -chdir=infra apply -input=false -auto-approve -var "project_id=${P}" -var "image=${IMAGE}"
terraform -chdir=infra output -raw url; echo
