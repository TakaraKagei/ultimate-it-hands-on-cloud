#!/usr/bin/env bash
# こもれび珈琲 需要予測：Vertex AI で学習 → Model Registry → 7日分のバッチ予測（CG01-ML-003）
# 使い方：cd gcp/08-ml/03-vertex && PROJECT_ID=... BUCKET=... bash run.sh
# 何度動かしても同じ結果になるように、「なければ作る」で書く。
set -euo pipefail

: "${PROJECT_ID:?PROJECT_ID を設定してください}"
B=${BUCKET:?BUCKET にバケットの名前を入れる（例：uitho-komorebi-自分で決めた6文字）}
REGION=asia-northeast1
N=uitho-komorebi
TAG=${TAG:-v1}                         # イメージと学習の結果の版。作り直したら変える
IMG=$REGION-docker.pkg.dev/$PROJECT_ID/$N/trainer:$TAG
# 予測のコンテナ。中の版（numpy 1.26.4・scikit-learn 1.6.1・joblib 1.5.3）に、requirements.txt をそろえる
SERVE=asia-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-6:latest
DAY=${DAY:-2026-01-01}
LABELS=project=uitho-cloud,lesson=08-ml
API=https://$REGION-aiplatform.googleapis.com/v1/projects/$PROJECT_ID/locations/$REGION

gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }
rest() { curl -sS -H "Authorization: Bearer $(gcloud auth print-access-token)" -H "Content-Type: application/json" "$@"; }

gc services enable aiplatform.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com

# 1. データの置き場所（公開しない）
gc storage buckets describe "gs://$B" >/dev/null 2>&1 ||
  gc storage buckets create "gs://$B" --location=$REGION --uniform-bucket-level-access \
    --public-access-prevention --default-storage-class=STANDARD
gc storage buckets update "gs://$B" --update-labels=$LABELS >/dev/null
gc storage cp ../data/sales_daily.csv "gs://$B/data/sales_daily.csv"

# 2. 学習のイメージ（Cloud Build で linux/amd64 に作る。手元の Mac が arm64 でも大丈夫）
gc artifacts repositories describe $N --location=$REGION >/dev/null 2>&1 ||
  gc artifacts repositories create $N --repository-format=docker --location=$REGION \
    --immutable-tags --labels=$LABELS
gc artifacts docker images describe "$IMG" >/dev/null 2>&1 ||
  gc builds submit trainer --region=$REGION --tag="$IMG"

# 3. カスタム学習ジョブ。終わるまで待つ
JOB=$(gc ai custom-jobs create --region=$REGION --display-name=$N-train-$TAG --labels=$LABELS \
  --worker-pool-spec=machine-type=e2-standard-4,replica-count=1,container-image-uri="$IMG" \
  --args=--data=gs://$B/data/sales_daily.csv,--model-dir=gs://$B/models/$TAG --format='value(name)')
echo "学習のジョブを待っています（準備に数分かかる）"
while :; do
  st=$(gc ai custom-jobs describe "$JOB" --region=$REGION --format='value(state)')
  case $st in JOB_STATE_SUCCEEDED) break ;; JOB_STATE_FAILED|JOB_STATE_CANCELLED) echo "学習：$st"; exit 1 ;; esac
  sleep 30
done
gc storage cat "gs://$B/models/$TAG/metrics.json"; echo

# 4. Model Registry に登録する。2回目からは同じモデルの新しい版にする（--parent-model は完全な名前）
PARENT=$(gc ai models list --region=$REGION --filter="displayName=$N-demand" --format='value(name)' | head -1)
gc ai models upload --region=$REGION --display-name=$N-demand --labels=$LABELS \
  --artifact-uri="gs://$B/models/$TAG" --container-image-uri=$SERVE --version-aliases="candidate-$TAG" \
  ${PARENT:+--parent-model=projects/$PROJECT_ID/locations/$REGION/models/$PARENT}
ID=$(gc ai models list --region=$REGION --filter="displayName=$N-demand" --format='value(name)' | head -1)
VER=$(gc ai models list-version "projects/$PROJECT_ID/locations/$REGION/models/$ID" --region=$REGION \
  --format='value(versionId)' | sort -n | tail -1)

# 5. 7日分の入力を作る（学習と同じ features.py）。手元に pandas がなくてよいように、
#    同じ Dockerfile で手元にもイメージを作り、その中で動かす（手元の CPU の種類のままでよい）
#    --pull：手元に別の CPU 向けのベースイメージだけがあると、作れないことがあった（毎回取り直す）
docker build --pull -q -t $N-trainer:local trainer >/dev/null
py() { docker run --rm -u "$(id -u):$(id -g)" -v "$(cd .. && pwd)":/w -w /w/03-vertex --entrypoint python $N-trainer:local "$@"; }
py trainer/make_instances.py ../data/sales_daily.csv ../data/forecast_0101.csv instances.jsonl keys.csv
gc storage cp instances.jsonl "gs://$B/batch/$DAY/instances.jsonl"

# 6. バッチ予測（gcloud にはないので REST で作る）。エンドポイントは作らない（常に動く料金がかからない）
BODY=$(cat <<JSON
{"displayName":"$N-$DAY-$TAG","model":"projects/$PROJECT_ID/locations/$REGION/models/$ID@$VER",
 "inputConfig":{"instancesFormat":"jsonl","gcsSource":{"uris":["gs://$B/batch/$DAY/instances.jsonl"]}},
 "outputConfig":{"predictionsFormat":"jsonl","gcsDestination":{"outputUriPrefix":"gs://$B/batch/$DAY/out-$TAG"}},
 "dedicatedResources":{"machineSpec":{"machineType":"e2-standard-2"},"startingReplicaCount":1},
 "labels":{"project":"uitho-cloud","lesson":"08-ml"}}
JSON
)
BJ=$(rest -X POST "$API/batchPredictionJobs" -d "$BODY" | python3 -c "import json,sys;print(json.load(sys.stdin)['name'])")
echo "バッチ予測を待っています（予測の機械の準備に数分かかる）"
while :; do
  r=$(rest "https://$REGION-aiplatform.googleapis.com/v1/$BJ")
  st=$(printf '%s' "$r" | python3 -c "import json,sys;print(json.loads(sys.stdin.read(),strict=False)['state'])")
  case $st in JOB_STATE_SUCCEEDED) break ;; JOB_STATE_FAILED|JOB_STATE_CANCELLED)
    printf '%s' "$r" | python3 -c "import json,sys;print(json.loads(sys.stdin.read(),strict=False).get('error'))"
    echo "Cloud Logging で resource.type=aiplatform.googleapis.com/BatchPredictionJob を見る"; exit 1 ;; esac
  sleep 30
done
rm -rf predictions && mkdir predictions
gc storage cp -r "gs://$B/batch/$DAY/out-$TAG/*" predictions/
OUT=$(dirname "$(find predictions -name 'prediction.results-*' | head -1)")
py trainer/compare.py "$OUT" keys.csv ../data/new_2026_01.csv   # 1月の実際の数と比べる
