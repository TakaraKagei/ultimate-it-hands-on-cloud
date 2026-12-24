#!/usr/bin/env bash
# シフトくん：GKE Autopilot のクラスタ・イメージ・テナントのバケットと権限を作る（CG01-K8S-002）
# 使い方：cd gcp/10-k8s/02-gke && bash setup.sh
set -euo pipefail
P=$(gcloud config get-value project)
N=$(gcloud projects describe "$P" --format="value(projectNumber)")
R=asia-northeast1
SUF=${P##*-}; SUF=${SUF: -6}
LABELS=project=uitho-cloud,lesson=10-k8s

gcloud services enable container.googleapis.com

# 1. イメージ（手元の docker の設定を変えずに、Cloud Build で作る）
gcloud artifacts repositories describe uitho-shift --location=$R >/dev/null 2>&1 || \
  gcloud artifacts repositories create uitho-shift --location=$R --repository-format=docker --labels=$LABELS
IMAGE=$R-docker.pkg.dev/$P/uitho-shift/api:v1
gcloud builds submit ../app --tag "$IMAGE" --region=$R --quiet >/dev/null

# 2. クラスタ（Autopilot。ノードの管理と、Workload Identity・Dataplane V2 は最初から有効）
gcloud container clusters describe uitho-shift --region=$R >/dev/null 2>&1 || \
  gcloud container clusters create-auto uitho-shift --region=$R --labels=$LABELS --release-channel=regular
gcloud container clusters get-credentials uitho-shift --region=$R

# 3. テナントごとのバケットと、そのテナントの Kubernetes サービスアカウントだけに読む権限
for T in $(awk '/^  - id:/ {print $3}' ../data/tenants.yml); do
  B=uitho-shift-$T-$SUF
  gcloud storage buckets describe gs://$B >/dev/null 2>&1 || \
    gcloud storage buckets create gs://$B --location=$R --uniform-bucket-level-access \
      --public-access-prevention --default-storage-class=STANDARD
  gcloud storage buckets update gs://$B --update-labels=$LABELS,tenant=$T >/dev/null
  gcloud storage cp ../data/shifts/$T.json gs://$B/shifts.json --quiet
  # Workload Identity Federation for GKE：Google のサービスアカウントを作らずに、KSA そのものに権限を渡す
  gcloud storage buckets add-iam-policy-binding gs://$B --role=roles/storage.objectViewer \
    --member="principal://iam.googleapis.com/projects/$N/locations/global/workloadIdentityPools/$P.svc.id.goog/subject/ns/tenant-$T/sa/api" >/dev/null
done
echo "IMAGE=$IMAGE"
