#!/usr/bin/env bash
set -uo pipefail
: "${PROJECT_ID:?}" "${SUFFIX:?}"
bq --project_id "$PROJECT_ID" rm -r -f -d uitho_sakura
gcloud storage rm -r "gs://uitho-sakura-raw-$SUFFIX" --project "$PROJECT_ID" --quiet
