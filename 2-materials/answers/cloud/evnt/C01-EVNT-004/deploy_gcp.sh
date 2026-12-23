#!/usr/bin/env bash
# フォトブックの注文のワークフローを Google Cloud に作る
set -euo pipefail
: "${PROJECT_ID:?PROJECT_ID を指定してください}"
REGION=asia-northeast1
NAME=uitho-book
SVC_SA=$NAME-services@$PROJECT_ID.iam.gserviceaccount.com
WF_SA=$NAME-workflow@$PROJECT_ID.iam.gserviceaccount.com
LABELS=project=uitho-cloud,lesson=05-evnt
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }

for sa in "$NAME-services" "$NAME-workflow"; do
  gc iam service-accounts describe "$sa@$PROJECT_ID.iam.gserviceaccount.com" > /dev/null 2>&1 ||
    gc iam service-accounts create "$sa"
done
# 作ったばかりのサービスアカウントは、IAM に行き渡るまで数十秒かかることがある。待ってやり直す
for i in 1 2 3 4 5 6; do
  gc projects add-iam-policy-binding "$PROJECT_ID" --condition None \
    --member "serviceAccount:$SVC_SA" --role roles/datastore.user > /dev/null 2>&1 && break
  [ "$i" = 6 ] && { echo "権限を付けられませんでした"; exit 1; }
  sleep 10
done

# 外のサービスのまねっこ。呼べるのはワークフローだけ
gc run deploy "$NAME-services" --source services --function http --base-image python313 \
  --region "$REGION" --service-account "$SVC_SA" --set-env-vars STORE=firestore \
  --max-instances 3 --no-allow-unauthenticated --labels "$LABELS"
gc run services add-iam-policy-binding "$NAME-services" --region "$REGION" \
  --member "serviceAccount:$WF_SA" --role roles/run.invoker > /dev/null
URL=$(gc run services describe "$NAME-services" --region "$REGION" --format 'value(status.url)')

gc workflows deploy "$NAME-order" --location "$REGION" --source workflow.yaml \
  --service-account "$WF_SA" --set-env-vars "SERVICES_URL=$URL" --labels "$LABELS"
