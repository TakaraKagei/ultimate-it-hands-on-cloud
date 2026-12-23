#!/bin/sh
# 練習用の環境に、安全のための設定（ガードレール）ができているかを確かめる。
# 何も作らず、読むだけ。費用はかからない。
#
#   BILLING_ACCOUNT=請求先アカウントのID PROJECT_ID=練習用プロジェクトのID ./guardrails.sh

echo "== いまログインしている人（自分のアカウントがよい）"
gcloud auth list --filter=status:ACTIVE --format="table(status,account)"

echo "== 練習用のプロジェクトとラベル"
gcloud projects describe "$PROJECT_ID" --format="value(projectId,labels)"

echo "== オーナーを持つ人（少ないほどよい）"
gcloud projects get-iam-policy "$PROJECT_ID" \
  --flatten="bindings[].members" --filter="bindings.role:roles/owner" --format="value(bindings.members)"

echo "== 自分で作ったサービスアカウントの鍵（何も出ないのがよい）"
for sa in $(gcloud iam service-accounts list --project "$PROJECT_ID" --format="value(email)"); do
  gcloud iam service-accounts keys list --iam-account "$sa" --managed-by=user --project "$PROJECT_ID" \
    --format="value(name.basename(),validAfterTime)"
done

echo "== 予算"
gcloud billing budgets list --billing-account="$BILLING_ACCOUNT" \
  --format="table(displayName,amount.specifiedAmount.units,amount.specifiedAmount.currencyCode)"
