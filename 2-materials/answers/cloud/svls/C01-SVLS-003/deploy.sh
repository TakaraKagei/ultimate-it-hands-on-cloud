#!/usr/bin/env bash
# エントリー受付を Cloud Run functions に出す（何度動かしても同じ結果になる）
set -euo pipefail

: "${PROJECT_ID:?PROJECT_ID を指定してください}"
REGION=asia-northeast1
NAME=uitho-entry
SA=uitho-entry-fn
LABELS=project=uitho-cloud,lesson=04-svls

gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }

# 1. 関数専用のサービスアカウントと、Firestore の読み書きだけの権限
gc iam service-accounts describe "$SA@$PROJECT_ID.iam.gserviceaccount.com" > /dev/null 2>&1 ||
  gc iam service-accounts create "$SA" --display-name "entry function"
gc projects add-iam-policy-binding "$PROJECT_ID" --condition None \
  --member "serviceAccount:$SA@$PROJECT_ID.iam.gserviceaccount.com" --role roles/datastore.user > /dev/null

# 2. 申し込みを、大会の90日後に消す（TTL のポリシー）
gc firestore fields ttls update expires_at --collection-group entries --enable-ttl --async > /dev/null || true

# 3. 枠を「種目が同じ」かつ「残りがある」で探す・合計するための複合インデックス（ないと FAILED_PRECONDITION）
# （value(name) は末尾の ID だけを返すので、JSON の name で、どのコレクションの索引かを見る）
if ! gc firestore indexes composite list --format json | grep -q '/collectionGroups/shards/'; then
  gc firestore indexes composite create --collection-group shards \
    --field-config field-path=category,order=ascending \
    --field-config field-path=remaining,order=ascending
fi

# 4. 関数を出す。ログインの確かめはアプリの中で行うので、呼び出し自体はだれでもできる
gc run deploy "$NAME" \
  --source src --function entry --base-image python313 \
  --region "$REGION" \
  --service-account "$SA@$PROJECT_ID.iam.gserviceaccount.com" \
  --set-env-vars "RACE_ID=2027,RACE_DATE=2027-03-14" \
  --cpu 1 --memory 512Mi --concurrency 40 \
  --min-instances 0 --max-instances 20 \
  --allow-unauthenticated \
  --labels "$LABELS"

gc run services describe "$NAME" --region "$REGION" --format 'value(status.url)'
