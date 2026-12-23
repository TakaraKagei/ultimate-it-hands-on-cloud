#!/usr/bin/env bash
# 異常を見つけて知らせる：Pub/Sub（push）→ Cloud Run（重複は Firestore で1回に）→ ログベースの指標 → アラート
set -euo pipefail
: "${PROJECT_ID:?PROJECT_ID を指定してください}"
REGION=asia-northeast1
SVC=uitho-hinata-detector
SA=uitho-hinata-detector@$PROJECT_ID.iam.gserviceaccount.com
PUSHER=uitho-hinata-pusher@$PROJECT_ID.iam.gserviceaccount.com
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }

# 1) サービスアカウント：検知役（Firestore に書く）と、push で呼ぶ役（Cloud Run を呼ぶだけ）
for name in uitho-hinata-detector uitho-hinata-pusher; do
  gc iam service-accounts describe "$name@$PROJECT_ID.iam.gserviceaccount.com" > /dev/null 2>&1 ||
    gc iam service-accounts create "$name"
done
for role in roles/datastore.user roles/logging.logWriter; do
  for i in 1 2 3 4 5; do  # 作ったばかりのサービスアカウントは、すぐには見えないことがある
    gc projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$SA" --role "$role" \
      --condition None > /dev/null && break
    sleep 10
  done
done

# 2) Firestore：重複を見分ける文書は、1日で自動で消す（TTL）
gc firestore fields ttls update expires --collection-group uitho-hinata-seen --enable-ttl --async > /dev/null

# 3) Cloud Run：認証なしでは呼べない
gc run deploy "$SVC" --source detector --region "$REGION" --service-account "$SA" \
  --no-allow-unauthenticated --max-instances 3 --concurrency 80 \
  --labels project=uitho-cloud,lesson=07-strm
URL=$(gc run services describe "$SVC" --region "$REGION" --format 'value(status.url)')
gc run services add-iam-policy-binding "$SVC" --region "$REGION" \
  --member "serviceAccount:$PUSHER" --role roles/run.invoker > /dev/null

# 4) push のサブスクリプション：失敗したら間隔を空けて送り直し、5回でだめならデッドレターへ
if ! gc pubsub subscriptions describe uitho-hinata-readings-detect > /dev/null 2>&1; then
  gc pubsub subscriptions create uitho-hinata-readings-detect --topic uitho-hinata-readings \
    --push-endpoint "$URL/" --push-auth-service-account "$PUSHER" --ack-deadline 30 \
    --min-retry-delay 10s --max-retry-delay 600s \
    --dead-letter-topic uitho-hinata-readings-dead --max-delivery-attempts 5
  NUM=$(gc projects describe "$PROJECT_ID" --format 'value(projectNumber)')
  gc pubsub subscriptions add-iam-policy-binding uitho-hinata-readings-detect \
    --member "serviceAccount:service-$NUM@gcp-sa-pubsub.iam.gserviceaccount.com" --role roles/pubsub.subscriber > /dev/null
fi

# 5) ログベースの指標とアラート（同じ名前のものがあれば作らない）
gc logging metrics describe uitho-hinata-hot > /dev/null 2>&1 ||
  gc logging metrics create uitho-hinata-hot --config-from-file monitoring/hot_metric.yaml
for p in hot silent; do
  if [ -z "$(gc monitoring policies list --filter "displayName=uitho-hinata-$p" --format 'value(name)')" ]; then
    gc monitoring policies create --policy-from-file "monitoring/${p}_policy.json"
  fi
done
echo "検知役：$URL"
