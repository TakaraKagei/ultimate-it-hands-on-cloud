#!/usr/bin/env bash
# ほしぞら会計事務所 社内規程Q&A：BigQuery のデータセット・接続・埋め込みのモデルを作る（CG01-GENAI-002）
# 使い方：cd gcp/09-genai/02-vertex && bash setup.sh
set -euo pipefail
P=$(gcloud config get-value project)
L=asia-northeast1
D=uitho_hoshizora

# 1. データセット（東京。ラベルで、この教材のものと分かるようにする）
bq --location=$L show $D >/dev/null 2>&1 || \
  bq --location=$L mk --dataset --label=project:uitho-cloud --label=lesson:09-genai $P:$D

# 2. Vertex AI を呼ぶための接続（BigQuery が、接続のサービスアカウントで Vertex AI を呼ぶ）
bq --location=$L show --connection $P.$L.uitho-hoshizora-vertex >/dev/null 2>&1 || \
  bq --location=$L mk --connection --connection_type=CLOUD_RESOURCE --project_id=$P uitho-hoshizora-vertex
SA=$(bq --location=$L show --format=json --connection $P.$L.uitho-hoshizora-vertex \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['cloudResource']['serviceAccountId'])")

# 3. 接続のサービスアカウントに、Vertex AI のモデルを使う権限だけを渡す
gcloud projects add-iam-policy-binding $P --member="serviceAccount:$SA" \
  --role=roles/aiplatform.user --condition=None --quiet >/dev/null

# 4. 埋め込みのリモートモデル（権限が行き渡るまで、1分ほどかかることがある）
for i in 1 2 3 4 5 6; do
  if bq query --location=$L --use_legacy_sql=false --quiet \
    "CREATE OR REPLACE MODEL \`$P.$D.embedder\`
     REMOTE WITH CONNECTION \`$P.$L.uitho-hoshizora-vertex\`
     OPTIONS (ENDPOINT = 'gemini-embedding-001')" >/dev/null; then
    echo "ready: $D.embedder"; exit 0
  fi
  sleep 20
done
exit 1
