#!/usr/bin/env bash
# ほしぞら会計事務所 社内規程Q&A：Bedrock Guardrails を作り、版を作る（CA01-GENAI-003）
# 使い方：cd aws/09-genai/03-guardrails && bash setup_guardrail.sh
set -euo pipefail
export AWS_REGION=${AWS_REGION:-ap-northeast-1}
N=uitho-hoshizora-qa

ID=$(aws bedrock list-guardrails --query "guardrails[?name=='$N'].id | [0]" --output text)
if [ "$ID" = "None" ] || [ -z "$ID" ]; then
  ID=$(aws bedrock create-guardrail --cli-input-json file://guardrail.json --query guardrailId --output text)
else
  # 設定を直したときは、下書き（DRAFT）を書き換える
  python3 -c "import json; d=json.load(open('guardrail.json')); d.pop('tags'); d['guardrailIdentifier']='$ID'; json.dump(d, open('update.json','w'), ensure_ascii=False)"
  aws bedrock update-guardrail --cli-input-json file://update.json >/dev/null
fi
# アプリからは、番号の付いた版を使う（下書きは書き換わるので、本番では使わない）
V=$(aws bedrock create-guardrail-version --guardrail-identifier "$ID" --query version --output text)
echo "export GUARDRAIL_ID=$ID GUARDRAIL_VERSION=$V"
