#!/usr/bin/env bash
set -uo pipefail
: "${PROJECT_ID:?}"
gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
gc pubsub subscriptions delete uitho-hinata-readings-bq uitho-hinata-readings-dead-hold
gc pubsub topics delete uitho-hinata-readings uitho-hinata-readings-dead
gc pubsub schemas delete uitho-hinata-reading
bq --project_id "$PROJECT_ID" rm -r -f -d uitho_hinata
