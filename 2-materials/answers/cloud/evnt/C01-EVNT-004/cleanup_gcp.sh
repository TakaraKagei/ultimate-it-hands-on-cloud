#!/usr/bin/env bash
set -uo pipefail
: "${PROJECT_ID:?}"
REGION=asia-northeast1
NAME=uitho-book
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
gc workflows delete "$NAME-order" --location "$REGION"
gc run services delete "$NAME-services" --region "$REGION"
gc projects remove-iam-policy-binding "$PROJECT_ID" --condition None \
  --member "serviceAccount:$NAME-services@$PROJECT_ID.iam.gserviceaccount.com" --role roles/datastore.user > /dev/null
gc iam service-accounts delete "$NAME-services@$PROJECT_ID.iam.gserviceaccount.com"
gc iam service-accounts delete "$NAME-workflow@$PROJECT_ID.iam.gserviceaccount.com"
gc artifacts repositories delete cloud-run-source-deploy --location "$REGION"
gc storage rm -r "gs://run-sources-$PROJECT_ID-$REGION"
