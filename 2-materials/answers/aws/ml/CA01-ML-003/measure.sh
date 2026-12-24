#!/usr/bin/env bash
# 1回呼んで、かかった時間を測る（CA01-ML-003）
# 使い方：bash measure.sh [回数]   … 入力は 02 で作った instances.jsonl の最初の15行（1日分）
set -euo pipefail
export AWS_REGION=ap-northeast-1
N=uitho-komorebi
COUNT=${1:-1}
BODY=$(head -15 ../02-sagemaker/instances.jsonl | python3 -c \
  "import sys,json; print(json.dumps({'instances': [json.loads(l) for l in sys.stdin]}))")
ms() { python3 -c 'import time; print(int(time.time() * 1000))'; }
for _ in $(seq "$COUNT"); do
  t0=$(ms)
  aws sagemaker-runtime invoke-endpoint --endpoint-name $N --content-type application/json \
    --cli-binary-format raw-in-base64-out --body "$BODY" out.json >/dev/null
  echo "$(date +%T) $(( $(ms) - t0 ))ms $(head -c 60 out.json)"
done
