#!/usr/bin/env bash
# こもれび珈琲 需要予測：学び直しのパイプライン（Vertex AI Pipelines）を動かす（CG01-ML-004）
# 使い方：cd gcp/08-ml/04-pipeline && PROJECT_ID=... BUCKET=... TAG=... bash run.sh [合格の線]
#   先に：python3 -m venv .venv-kfp && .venv-kfp/bin/pip install -r requirements-pipeline.txt
set -euo pipefail

: "${PROJECT_ID:?PROJECT_ID を設定してください}"
B=${BUCKET:?BUCKET に03のバケットの名前を入れる}
TAG=${TAG:?TAG に03で作った学習のイメージのタグを入れる}
REGION=asia-northeast1
N=uitho-komorebi
SA=$N-pipeline@$PROJECT_ID.iam.gserviceaccount.com
IMG=$REGION-docker.pkg.dev/$PROJECT_ID/$N/trainer:$TAG
MAX_WAPE=${1:-16.8}
PY=${PY:-.venv-kfp/bin/python}
API=https://$REGION-aiplatform.googleapis.com/v1/projects/$PROJECT_ID/locations/$REGION

gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
rest() { curl -sS -H "Authorization: Bearer $(gcloud auth print-access-token)" -H "Content-Type: application/json" "$@"; }

# 1. パイプライン専用のサービスアカウント。Vertex AI を使う・このバケット・このリポジトリだけ
if ! gc iam service-accounts describe "$SA" >/dev/null 2>&1; then
  gc iam service-accounts create $N-pipeline --display-name "komorebi retrain pipeline"
  sleep 10
fi
gc projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$SA" \
  --role roles/aiplatform.user --condition None >/dev/null
gc storage buckets add-iam-policy-binding "gs://$B" --member "serviceAccount:$SA" --role roles/storage.objectUser >/dev/null
gc storage buckets add-iam-policy-binding "gs://$B" --member "serviceAccount:$SA" --role roles/storage.legacyBucketReader >/dev/null
gc artifacts repositories add-iam-policy-binding $N --location $REGION --member "serviceAccount:$SA" \
  --role roles/artifactregistry.reader >/dev/null

# 2. 1月の実際の数を足したデータ（見出しの行は1回だけ）
{ cat ../data/sales_daily.csv; tail -n +2 ../data/new_2026_01.csv; } > sales_2026_01.csv
gc storage cp sales_2026_01.csv "gs://$B/data-2026-01/sales_daily.csv"

# 3. コンパイルして、パイプラインのジョブを作る（REST。本文は pipeline.yaml を JSON にしたもの）
"$PY" pipeline.py "$IMG"
BODY=$("$PY" - <<PYEOF
import json, yaml
print(json.dumps({
  "displayName": "$N-retrain",
  "pipelineSpec": yaml.safe_load(open("pipeline.yaml")),
  "serviceAccount": "$SA",
  "labels": {"project": "uitho-cloud", "lesson": "08-ml"},
  "runtimeConfig": {
    "gcsOutputDirectory": "gs://$B/pipeline-root",
    "parameterValues": {"project": "$PROJECT_ID", "data": "gs://$B/data-2026-01/sales_daily.csv",
                        "cutoff": "2026-01-03", "max_wape": $MAX_WAPE}}}))
PYEOF
)
r=$(rest -X POST "$API/pipelineJobs" -d "$BODY")
JOB=$(printf '%s' "$r" | python3 -c "import json,sys; print(json.loads(sys.stdin.read(), strict=False)['name'])") ||
  { echo "$r"; exit 1; }
echo "パイプラインを待っています（10分以上かかる）"
while :; do
  r=$(rest "https://$REGION-aiplatform.googleapis.com/v1/$JOB")
  st=$(printf '%s' "$r" | python3 -c "import json,sys; print(json.loads(sys.stdin.read(), strict=False)['state'])")
  case $st in PIPELINE_STATE_SUCCEEDED|PIPELINE_STATE_FAILED|PIPELINE_STATE_CANCELLED) break ;; esac
  sleep 30
done
echo "結果：$st"
printf '%s' "$r" | python3 -c "
import json, sys
d = json.loads(sys.stdin.read(), strict=False)
for t in d.get('jobDetail', {}).get('taskDetails', []):
    print(t.get('taskName'), t.get('state'), (t.get('error') or {}).get('message', '')[:200])"
ID=$(gc ai models list --region=$REGION --filter="displayName=$N-demand" --format='value(name)' | head -1)
gc ai models list-version "projects/$PROJECT_ID/locations/$REGION/models/$ID" --region=$REGION \
  --format='table(versionId,versionAliases.list(),versionDescription)'
