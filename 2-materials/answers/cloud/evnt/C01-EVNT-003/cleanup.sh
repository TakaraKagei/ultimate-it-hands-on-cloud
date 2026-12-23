#!/usr/bin/env bash
# deploy.sh で作ったものを、すべて消す
set -uo pipefail
: "${PROJECT_ID:?}"; : "${SUFFIX:?}"
REGION=asia-northeast1
NAME=uitho-photo
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
RUN_SA=$NAME-run@$PROJECT_ID.iam.gserviceaccount.com
TRIGGER_SA=$NAME-trigger@$PROJECT_ID.iam.gserviceaccount.com

gc eventarc triggers delete "$NAME-upload" --location "$REGION"          # トリガーの Pub/Sub も一緒に消える
gc run services delete "$NAME-resize" --region "$REGION"
gc pubsub subscriptions delete "$NAME-dead-hold"
gc pubsub topics delete "$NAME-dead"
gc storage rm -r "gs://$NAME-upload-$SUFFIX" "gs://$NAME-public-$SUFFIX"
gc projects remove-iam-policy-binding "$PROJECT_ID" --condition None --member "serviceAccount:$RUN_SA" --role roles/datastore.user > /dev/null
gc projects remove-iam-policy-binding "$PROJECT_ID" --condition None --member "serviceAccount:$TRIGGER_SA" --role roles/eventarc.eventReceiver > /dev/null
gc iam service-accounts delete "$RUN_SA"
gc iam service-accounts delete "$TRIGGER_SA"
# --source のデプロイで自動で作られたもの
gc artifacts repositories delete cloud-run-source-deploy --location "$REGION"
gc storage rm -r "gs://run-sources-$PROJECT_ID-$REGION"
# Cloud Storage のエージェントへの pubsub.publisher は、ほかの章でも使うので残す（消すなら remove-iam-policy-binding）
