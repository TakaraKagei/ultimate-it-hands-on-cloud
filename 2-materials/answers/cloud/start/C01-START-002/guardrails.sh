#!/bin/sh
# 練習用の環境に、安全のための設定（ガードレール）ができているかを確かめる。
# 何も作らず、読むだけ。費用はかからない。
#
#   BILLING_ACCOUNT=請求先アカウントのID PROJECT_ID=練習用プロジェクトのID ./guardrails.sh

echo "== AWS：ルートユーザーのMFAとアクセスキー（MFAは1、キーは0がよい）"
aws iam get-account-summary \
  --query 'SummaryMap.{AccountMFAEnabled:AccountMFAEnabled,AccountAccessKeysPresent:AccountAccessKeysPresent}'

echo "== AWS：いま使っているのは、ルートユーザーではないか"
aws sts get-caller-identity --query Arn --output text

echo "== AWS：予算"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
aws budgets describe-budgets --account-id "$ACCOUNT_ID" \
  --query 'Budgets[].{name:BudgetName,limit:BudgetLimit.Amount,unit:BudgetLimit.Unit}' --output table

echo "== Google Cloud：練習用のプロジェクトとラベル"
gcloud projects describe "$PROJECT_ID" --format="value(projectId,labels)"

echo "== Google Cloud：予算"
gcloud billing budgets list --billing-account="$BILLING_ACCOUNT" \
  --format="table(displayName,amount.specifiedAmount.units,amount.specifiedAmount.currencyCode)"
