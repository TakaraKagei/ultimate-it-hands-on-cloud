#!/usr/bin/env bash
# 毎朝の集計（Cloud Run ジョブ＋Cloud Scheduler）を作る。02のレッスンのデータセットとバケットを使う
set -euo pipefail
: "${PROJECT_ID:?PROJECT_ID を指定してください}"
: "${SUFFIX:?02で使った SUFFIX を指定してください}"
REGION=asia-northeast1
BUCKET=uitho-sakura-raw-$SUFFIX
JOB=uitho-sakura-daily
RUN_SA=uitho-sakura-job@$PROJECT_ID.iam.gserviceaccount.com
SCHED_SA=uitho-sakura-sched@$PROJECT_ID.iam.gserviceaccount.com
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }

bq --project_id "$PROJECT_ID" query --use_legacy_sql=false < sql/bq_daily_summary.sql

for sa in uitho-sakura-job uitho-sakura-sched; do
  gc iam service-accounts describe "$sa@$PROJECT_ID.iam.gserviceaccount.com" > /dev/null 2>&1 ||
    gc iam service-accounts create "$sa"
done
# ジョブの権限：クエリを流す（プロジェクト）、このデータセットを読み書きする、届いたファイルを読む
for i in 1 2 3 4 5 6; do  # 作ったばかりのサービスアカウントは、行き渡るまで待つ
  gc projects add-iam-policy-binding "$PROJECT_ID" --condition None \
    --member "serviceAccount:$RUN_SA" --role roles/bigquery.jobUser > /dev/null 2>&1 && break
  [ "$i" = 6 ] && exit 1
  sleep 10
done
bq --project_id "$PROJECT_ID" query --use_legacy_sql=false \
  "GRANT \`roles/bigquery.dataEditor\` ON SCHEMA uitho_sakura TO 'serviceAccount:$RUN_SA'"
gc storage buckets add-iam-policy-binding "gs://$BUCKET" \
  --member "serviceAccount:$RUN_SA" --role roles/storage.objectViewer > /dev/null

# 品質の問題は、やり直しても直らない。--max-retries 0 で、失敗としてすぐ終える
gc run jobs deploy "$JOB" --source job --region "$REGION" --service-account "$RUN_SA" \
  --set-env-vars "ENGINE=bigquery,PROJECT_ID=$PROJECT_ID,DATASET=uitho_sakura,BUCKET=$BUCKET" \
  --max-retries 0 --task-timeout 10m --memory 512Mi --labels project=uitho-cloud,lesson=06-data

# 毎朝6時（日本時間）に、前日分を集計する。Scheduler のサービスアカウントは、このジョブを動かせるだけ
gc run jobs add-iam-policy-binding "$JOB" --region "$REGION" \
  --member "serviceAccount:$SCHED_SA" --role roles/run.invoker > /dev/null
URI="https://run.googleapis.com/v2/projects/$PROJECT_ID/locations/$REGION/jobs/$JOB:run"
if gc scheduler jobs describe "$JOB" --location "$REGION" > /dev/null 2>&1; then
  ACTION=update
else
  ACTION=create
fi
gc scheduler jobs "$ACTION" http "$JOB" --location "$REGION" \
  --schedule "0 6 * * *" --time-zone "Asia/Tokyo" --uri "$URI" --http-method POST \
  --oauth-service-account-email "$SCHED_SA" --attempt-deadline 60s
