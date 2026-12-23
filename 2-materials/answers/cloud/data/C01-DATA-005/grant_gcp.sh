#!/usr/bin/env bash
# ビューを作り、元のデータセットに「承認済みビュー」として登録し、相手ごとに権限を付ける
set -euo pipefail
: "${PROJECT_ID:?}"
: "${ANALYSTS:?分析担当（会員番号なし）のメンバー。例：group:analysts@example.com}"
: "${STORE_MANAGERS:?店長のグループ。例：group:store-managers@example.com}"
bqq() { bq --project_id "$PROJECT_ID" query --use_legacy_sql=false --maximum_bytes_billed=100000000 "$@"; }

bqq < sql/bq_tables.sql
bqq < sql/bq_views.sql

# ビューが元の表を読めるように、元のデータセットに承認済みビューとして登録する
# 見る人には、元のデータセットの権限を付けない
python3 authorize_views.py "$PROJECT_ID" uitho_sakura \
  uitho_sakura_analytics.sales uitho_sakura_store.daily_summary

# 見る人には、ビューのデータセットの閲覧と、クエリを流す権限（プロジェクト）だけ
bqq "GRANT \`roles/bigquery.dataViewer\` ON SCHEMA uitho_sakura_analytics TO '$ANALYSTS'"
bqq "GRANT \`roles/bigquery.dataViewer\` ON SCHEMA uitho_sakura_store TO '$STORE_MANAGERS'"
for m in "$ANALYSTS" "$STORE_MANAGERS"; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --condition None \
    --member "$m" --role roles/bigquery.jobUser > /dev/null
done
