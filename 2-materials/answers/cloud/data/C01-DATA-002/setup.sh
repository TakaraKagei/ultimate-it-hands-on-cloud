#!/usr/bin/env bash
# データを Cloud Storage に上げ、BigQuery のデータセットと表を作る
set -euo pipefail
: "${PROJECT_ID:?PROJECT_ID を指定してください}"
: "${SUFFIX:?SUFFIX を指定してください（例：openssl rand -hex 3）}"
: "${DATA:?DATA に make_sales.py の出力フォルダを指定してください}"
LOCATION=asia-northeast1
BUCKET=uitho-sakura-raw-$SUFFIX
LABELS=project=uitho-cloud,lesson=06-data

gcloud storage buckets describe "gs://$BUCKET" --project "$PROJECT_ID" > /dev/null 2>&1 ||
  gcloud storage buckets create "gs://$BUCKET" --project "$PROJECT_ID" --location "$LOCATION" \
    --uniform-bucket-level-access --public-access-prevention --default-storage-class STANDARD
gcloud storage buckets update "gs://$BUCKET" --project "$PROJECT_ID" --update-labels "$LABELS"

# 届いたままの形で残す（R6）。店と本の一覧は、表ごとのフォルダに置く
gcloud storage rsync -r "$DATA/sales" "gs://$BUCKET/raw/sales"
gcloud storage rsync -r "$DATA/control" "gs://$BUCKET/raw/control"
gcloud storage cp "$DATA/master/stores.csv" "gs://$BUCKET/raw/master/stores/stores.csv"
gcloud storage cp "$DATA/master/books.csv" "gs://$BUCKET/raw/master/books/books.csv"

bq --project_id "$PROJECT_ID" show uitho_sakura > /dev/null 2>&1 ||
  bq --project_id "$PROJECT_ID" mk --dataset --location "$LOCATION" --label project:uitho-cloud uitho_sakura

for f in sql/01_raw_external.sql sql/02_sales.sql; do
  sed "s/\${bucket}/$BUCKET/g" "$f" |
    bq --project_id "$PROJECT_ID" query --use_legacy_sql=false --maximum_bytes_billed=2000000000
done
