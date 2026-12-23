#!/usr/bin/env bash
set -uo pipefail
: "${PROJECT_ID:?}"
REGION=asia-northeast1
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
for p in hot silent; do
  for name in $(gc monitoring policies list --filter "displayName=uitho-hinata-$p" --format 'value(name)'); do
    gc monitoring policies delete "$name"
  done
done
gc logging metrics delete uitho-hinata-hot
gc pubsub subscriptions delete uitho-hinata-readings-detect
gc run services delete uitho-hinata-detector --region "$REGION"
SA=uitho-hinata-detector@$PROJECT_ID.iam.gserviceaccount.com
for role in roles/datastore.user roles/logging.logWriter; do
  gc projects remove-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$SA" --role "$role" --condition None > /dev/null
done
gc iam service-accounts delete "$SA"
gc iam service-accounts delete "uitho-hinata-pusher@$PROJECT_ID.iam.gserviceaccount.com"
gc firestore fields ttls update expires --collection-group uitho-hinata-seen --disable-ttl --async > /dev/null
# 重複を見分ける文書は、TTL を止める前に消しておく
gc firestore bulk-delete --collection-ids uitho-hinata-seen --async > /dev/null
# Cloud Build が作ったコンテナイメージ
gc artifacts docker images delete "$REGION-docker.pkg.dev/$PROJECT_ID/cloud-run-source-deploy/uitho-hinata-detector" --delete-tags > /dev/null 2>&1
