#!/bin/sh
# 練習用の環境に、安全のための設定（ガードレール）ができているかを確かめる。
# 何も作らず、読むだけ。費用はかからない。
#
#   ./guardrails.sh

echo "== AWS：ルートユーザーのMFAとアクセスキー（MFAは1、キーは0がよい）"
aws iam get-account-summary \
  --query 'SummaryMap.{AccountMFAEnabled:AccountMFAEnabled,AccountAccessKeysPresent:AccountAccessKeysPresent}'

echo "== AWS：いま使っているのは、ルートユーザーではないか"
aws sts get-caller-identity --query Arn --output text

echo "== AWS：予算"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
aws budgets describe-budgets --account-id "$ACCOUNT_ID" \
  --query 'Budgets[].{name:BudgetName,limit:BudgetLimit.Amount,unit:BudgetLimit.Unit}' --output table

echo "== AWS：印（project=uitho-cloud）の付いたリソース（片付けたあとは空がよい）"
aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=uitho-cloud \
  --query 'ResourceTagMappingList[].ResourceARN' --output text
