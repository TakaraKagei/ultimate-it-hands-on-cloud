#!/usr/bin/env bash
# 演習のスイッチ：API の環境変数を切り替える（CA01-OPS-002・003）。
# 使い方：bash switch.sh FAULT_RATE SLOW_MS [RELEASE]
#   例：bash switch.sh 0.3 0      決済の 30% を失敗させる
#       bash switch.sh 0 0        元に戻す
# 終わったら terraform apply で、Terraform の値に戻す。
set -euo pipefail
aws lambda update-function-configuration --function-name uitho-kodama-api \
  --environment "Variables={RELEASE=${3:-2027.07.1},FAULT_RATE=$1,SLOW_MS=$2}" \
  --query "Environment.Variables" --output json
