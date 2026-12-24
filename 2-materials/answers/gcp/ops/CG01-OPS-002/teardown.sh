#!/usr/bin/env bash
# CG01-OPS-002 で作ったものを、すべて消す。
set -euo pipefail
cd "$(dirname "$0")"
P=$(gcloud config get-value project 2>/dev/null)
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform -chdir=infra destroy -input=false -auto-approve -var "project_id=${P}" -var "image=unused"
gcloud artifacts repositories delete uitho-kodama --location=asia-northeast1 --quiet
