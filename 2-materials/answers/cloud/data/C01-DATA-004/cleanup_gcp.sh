#!/usr/bin/env bash
set -uo pipefail
: "${PROJECT_ID:?}"
REGION=asia-northeast1
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
gc scheduler jobs delete uitho-sakura-daily --location "$REGION"
gc run jobs delete uitho-sakura-daily --region "$REGION"
gc projects remove-iam-policy-binding "$PROJECT_ID" --condition None \
  --member "serviceAccount:uitho-sakura-job@$PROJECT_ID.iam.gserviceaccount.com" --role roles/bigquery.jobUser > /dev/null
for sa in uitho-sakura-job uitho-sakura-sched; do
  gc iam service-accounts delete "$sa@$PROJECT_ID.iam.gserviceaccount.com"
done
gc artifacts repositories delete cloud-run-source-deploy --location "$REGION"
gc storage rm -r "gs://run-sources-$PROJECT_ID-$REGION"
