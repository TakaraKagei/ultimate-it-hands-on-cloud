#!/usr/bin/env bash
# 演習のスイッチ：Cloud Run の環境変数を変え、新しいリビジョンを出す（CG01-OPS-002・003）。
# 使い方：bash switch.sh 失敗の割合 遅くするミリ秒 [版]
#   例）bash switch.sh 0.3 0        決済の30%を失敗させる
#       bash switch.sh 0 0          元に戻す
# Terraform は env の変更を無視する（api.tf の ignore_changes）。演習で変えても、apply で戻らない
set -euo pipefail
ENVS="FAULT_RATE=${1:?失敗の割合},SLOW_MS=${2:?遅くするミリ秒}"
[ -n "${3:-}" ] && ENVS="$ENVS,RELEASE=$3"
gcloud run services update uitho-kodama-api --region asia-northeast1 --quiet --update-env-vars "$ENVS"
echo "$(date +%T) $ENVS"
