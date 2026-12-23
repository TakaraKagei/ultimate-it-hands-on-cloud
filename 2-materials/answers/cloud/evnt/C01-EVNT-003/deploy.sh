#!/usr/bin/env bash
# フォトリレーの画像処理を Google Cloud に作る（何度動かしても同じ結果になる）
set -euo pipefail

: "${PROJECT_ID:?PROJECT_ID を指定してください}"
: "${SUFFIX:?SUFFIX を指定してください（例：openssl rand -hex 3）}"
REGION=asia-northeast1
NAME=uitho-photo
UP=gs://$NAME-upload-$SUFFIX
PUB=gs://$NAME-public-$SUFFIX
RUN_SA=$NAME-run@$PROJECT_ID.iam.gserviceaccount.com
TRIGGER_SA=$NAME-trigger@$PROJECT_ID.iam.gserviceaccount.com
LABELS=project=uitho-cloud,lesson=05-evnt
NUMBER=$(gcloud projects describe "$PROJECT_ID" --format 'value(projectNumber)')
PUBSUB_SA=service-$NUMBER@gcp-sa-pubsub.iam.gserviceaccount.com

gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
bind() { gc "$@" > /dev/null; }

# 1. バケット。直接の公開は禁止。原本は7日で消す
for b in "$UP" "$PUB"; do
  gc storage buckets describe "$b" > /dev/null 2>&1 ||
    gc storage buckets create "$b" --location "$REGION" --uniform-bucket-level-access \
      --public-access-prevention --default-storage-class STANDARD
  gc storage buckets update "$b" --update-labels "$LABELS" > /dev/null
done
cat > /tmp/uitho-lifecycle.json <<'JSON'
{"rule": [{"action": {"type": "Delete"}, "condition": {"age": 7, "matchesPrefix": ["uploads/"]}}]}
JSON
gc storage buckets update "$UP" --lifecycle-file /tmp/uitho-lifecycle.json > /dev/null

# 2. サービスアカウント：処理用（読む・書く・状態）と、トリガー用（呼び出すだけ）
for sa in "$NAME-run" "$NAME-trigger"; do
  gc iam service-accounts describe "$sa@$PROJECT_ID.iam.gserviceaccount.com" > /dev/null 2>&1 ||
    gc iam service-accounts create "$sa"
done
bind storage buckets add-iam-policy-binding "$UP" --member "serviceAccount:$RUN_SA" --role roles/storage.objectViewer
bind storage buckets add-iam-policy-binding "$PUB" --member "serviceAccount:$RUN_SA" --role roles/storage.objectUser  # 上書き（2回目）にも要る
bind projects add-iam-policy-binding "$PROJECT_ID" --condition None --member "serviceAccount:$RUN_SA" --role roles/datastore.user
bind projects add-iam-policy-binding "$PROJECT_ID" --condition None --member "serviceAccount:$TRIGGER_SA" --role roles/eventarc.eventReceiver

# 3. Cloud Storage のサービスエージェントが、Pub/Sub にイベントを出せるように
#    （gcloud storage service-agent の出力は、先頭に空白が付く。取り除かないと「存在しない」と言われる）
GCS_SA=$(gc storage service-agent | tr -d '[:space:]')
bind projects add-iam-policy-binding "$PROJECT_ID" --condition None --member "serviceAccount:$GCS_SA" --role roles/pubsub.publisher

# 4. 処理のサービス。計算に時間がかかるので、1インスタンス1件ずつ（--concurrency 1）
gc run deploy "$NAME-resize" \
  --source src --function resize --base-image python313 \
  --region "$REGION" --service-account "$RUN_SA" \
  --set-env-vars "PUBLIC_BUCKET=${PUB#gs://}" \
  --cpu 1 --memory 1Gi --concurrency 1 --timeout 60 \
  --min-instances 0 --max-instances 10 \
  --no-allow-unauthenticated --labels "$LABELS"
bind run services add-iam-policy-binding "$NAME-resize" --region "$REGION" \
  --member "serviceAccount:$TRIGGER_SA" --role roles/run.invoker

# 5. トリガー：原本のバケットに、オブジェクトができたら
gc eventarc triggers describe "$NAME-upload" --location "$REGION" > /dev/null 2>&1 ||
  gc eventarc triggers create "$NAME-upload" --location "$REGION" \
    --destination-run-service "$NAME-resize" --destination-run-region "$REGION" \
    --event-filters "type=google.cloud.storage.object.v1.finalized" \
    --event-filters "bucket=${UP#gs://}" \
    --service-account "$TRIGGER_SA" --labels "$LABELS"

# 6. デッドレター：5回届けても終わらなければ、別のトピックへ。やり直しの間隔も決める
SUB=$(gc eventarc triggers describe "$NAME-upload" --location "$REGION" --format 'value(transport.pubsub.subscription)')
gc pubsub topics describe "$NAME-dead" > /dev/null 2>&1 || gc pubsub topics create "$NAME-dead" --labels "$LABELS"
gc pubsub subscriptions describe "$NAME-dead-hold" > /dev/null 2>&1 ||
  gc pubsub subscriptions create "$NAME-dead-hold" --topic "$NAME-dead" --message-retention-duration 7d --labels "$LABELS"
bind pubsub topics add-iam-policy-binding "$NAME-dead" --member "serviceAccount:$PUBSUB_SA" --role roles/pubsub.publisher
bind pubsub subscriptions add-iam-policy-binding "$SUB" --member "serviceAccount:$PUBSUB_SA" --role roles/pubsub.subscriber
gc pubsub subscriptions update "$SUB" \
  --dead-letter-topic "$NAME-dead" --max-delivery-attempts 5 \
  --min-retry-delay 10s --max-retry-delay 60s > /dev/null

echo "upload: $UP"
echo "public: $PUB"
