#!/usr/bin/env bash
# ゆるりフィット 会員チェックインAPI を Cloud Run に届ける（CG01-CNTR-002）
# 使い方：PROJECT_ID=... bash deploy.sh        （03-cntr/02-cloudrun で動かす）
# 何度動かしても同じ結果になるように、「なければ作る」で書く。
set -euo pipefail

: "${PROJECT_ID:?PROJECT_ID を設定してください}"
REGION=asia-northeast1
NAME=uitho-checkin
REPO="$REGION-docker.pkg.dev/$PROJECT_ID/$NAME"
TAG="${TAG:-$(git rev-parse --short=12 HEAD)}"   # 中身ごとに決まる名前。latest は使わない
IMAGE="$REPO/api:$TAG"
SA="$NAME-run@$PROJECT_ID.iam.gserviceaccount.com"
SECRET=uitho-qr-secret
LABELS=project=uitho-cloud,lesson=03-cntr

gc() { gcloud --project "$PROJECT_ID" --quiet "$@"; }

# 0. Firestore のデータベース（プロジェクトに1つの (default)。無料枠はこの1つだけ）
gc firestore databases describe --database "(default)" >/dev/null 2>&1 ||
  gc firestore databases create --database="(default)" --location="$REGION" --type=firestore-native

# 1. イメージの置き場所（同じタグの上書きを禁止）
gc artifacts repositories describe "$NAME" --location "$REGION" >/dev/null 2>&1 ||
  gc artifacts repositories create "$NAME" --location "$REGION" --repository-format docker \
    --immutable-tags --labels "$LABELS"

# 2. Cloud Build でイメージを作る（Cloud Run は linux/amd64 が要る。手元の Mac が arm64 でも大丈夫）
gc artifacts docker images describe "$IMAGE" >/dev/null 2>&1 ||
  gc builds submit ../app --region "$REGION" --tag "$IMAGE"

# 3. Cloud Run 専用のサービスアカウントと、最小の権限
gc iam service-accounts describe "$SA" >/dev/null 2>&1 ||
  gc iam service-accounts create "$NAME-run" --display-name "checkin API on Cloud Run"
gc projects add-iam-policy-binding "$PROJECT_ID" --member "serviceAccount:$SA" \
  --role roles/datastore.user --condition None >/dev/null

# 4. QR の秘密（値は手元で作り、どこにも表示しない）
if ! gc secrets describe "$SECRET" >/dev/null 2>&1; then
  gc secrets create "$SECRET" --replication-policy user-managed --locations "$REGION" --labels "$LABELS"
  python3 -c "import secrets; print(secrets.token_hex(32), end='')" | gc secrets versions add "$SECRET" --data-file=-
fi
gc secrets add-iam-policy-binding "$SECRET" --member "serviceAccount:$SA" \
  --role roles/secretmanager.secretAccessor >/dev/null
VERSION=$(gc secrets versions list "$SECRET" --filter state=enabled --sort-by ~createTime --limit 1 --format 'value(name.basename())')

# 5. デプロイ
gc run deploy "$NAME" --region "$REGION" --image "$IMAGE" \
  --service-account "$SA" \
  --set-secrets "QR_SECRET=$SECRET:$VERSION" \
  --set-env-vars "STORE=firestore,COLLECTION=members,APP_VERSION=$TAG" \
  --cpu 1 --memory 512Mi --concurrency 80 \
  --min-instances 1 --max-instances 5 \
  --allow-unauthenticated \
  --labels "$LABELS"

gc run services describe "$NAME" --region "$REGION" --format 'value(status.url)'
