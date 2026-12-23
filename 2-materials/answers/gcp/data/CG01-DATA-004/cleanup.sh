#!/usr/bin/env bash
# このレッスンで作ったビューのデータセットと権限を消す（元のデータセットは02の cleanup.sh で消す）
set -uo pipefail
: "${PROJECT_ID:?}" "${ANALYSTS:?}" "${STORE_MANAGERS:?}"
for ds in uitho_sakura_analytics uitho_sakura_store; do
  bq --project_id "$PROJECT_ID" rm -r -f -d "$ds"
done
for m in "$ANALYSTS" "$STORE_MANAGERS"; do
  gcloud projects remove-iam-policy-binding "$PROJECT_ID" --condition None \
    --member "$m" --role roles/bigquery.jobUser --quiet > /dev/null
done
