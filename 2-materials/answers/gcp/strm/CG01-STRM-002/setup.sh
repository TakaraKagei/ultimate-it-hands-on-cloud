#!/usr/bin/env bash
# センサーの値を受ける：Pub/Sub のトピック（スキーマ付き）→ BigQuery サブスクリプション → 表
set -euo pipefail
: "${PROJECT_ID:?PROJECT_ID を指定してください}"
LOCATION=asia-northeast1
TOPIC=uitho-hinata-readings
DEAD=uitho-hinata-readings-dead
SUB=uitho-hinata-readings-bq
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
NUM=$(gc projects describe "$PROJECT_ID" --format 'value(projectNumber)')
PUBSUB_SA=service-$NUM@gcp-sa-pubsub.iam.gserviceaccount.com

# 1) スキーマ：形の合わないメッセージは、送る時点で断られる
gc pubsub schemas describe uitho-hinata-reading > /dev/null 2>&1 ||
  gc pubsub schemas create uitho-hinata-reading --type AVRO --definition-file sensor.avsc
gc pubsub topics describe "$TOPIC" > /dev/null 2>&1 ||
  gc pubsub topics create "$TOPIC" --schema uitho-hinata-reading --message-encoding JSON \
    --labels project=uitho-cloud,lesson=07-strm

# 2) 表とビュー
for f in sql/01_readings.sql sql/02_readings_clean.sql; do
  bq --project_id "$PROJECT_ID" --location "$LOCATION" query --use_legacy_sql=false < "$f"
done

# 3) 書き込めなかったメッセージの行き先（デッドレター）。Pub/Sub のサービスエージェントが、ここへ送る
gc pubsub topics describe "$DEAD" > /dev/null 2>&1 || gc pubsub topics create "$DEAD"
gc pubsub subscriptions describe "$DEAD-hold" > /dev/null 2>&1 ||
  gc pubsub subscriptions create "$DEAD-hold" --topic "$DEAD" --message-retention-duration 7d
gc pubsub topics add-iam-policy-binding "$DEAD" \
  --member "serviceAccount:$PUBSUB_SA" --role roles/pubsub.publisher > /dev/null

# 4) Pub/Sub のサービスエージェントが、この表だけに書けるように
bq --project_id "$PROJECT_ID" --location "$LOCATION" query --use_legacy_sql=false \
  "GRANT \`roles/bigquery.dataEditor\` ON TABLE uitho_hinata.readings TO 'serviceAccount:$PUBSUB_SA'"

# 5) BigQuery サブスクリプション：表の列に合わせて書き、Pub/Sub の情報（message_id・publish_time）も書く
if ! gc pubsub subscriptions describe "$SUB" > /dev/null 2>&1; then
  gc pubsub subscriptions create "$SUB" --topic "$TOPIC" \
    --bigquery-table "$PROJECT_ID:uitho_hinata.readings" --use-table-schema --write-metadata \
    --dead-letter-topic "$DEAD" --max-delivery-attempts 5
  gc pubsub subscriptions add-iam-policy-binding "$SUB" \
    --member "serviceAccount:$PUBSUB_SA" --role roles/pubsub.subscriber > /dev/null
fi
