#!/bin/bash
# ネットワークが、設計どおりにできているかを確かめる（読むだけ・費用はかからない）
#   使い方：NETWORK=uitho-maruyama bash netcheck.sh
set -u
: "${NETWORK:?NETWORK を指定してください}"
REGION=${REGION:-asia-northeast1}
HC="130.211.0.0/22,35.191.0.0/16"   # ロードバランサーのヘルスチェックの範囲（並べ替えたもの）
IAP="35.235.240.0/20"                # IAP の TCP 転送の範囲
fail=0
ok() { echo "OK   $1"; }
ng() { echo "NG   $1"; fail=1; }

mode=$(gcloud compute networks describe "$NETWORK" --format='value(x_gcloud_subnet_mode)' 2>/dev/null) \
  || { echo "ネットワーク $NETWORK が見つかりません"; exit 1; }
[ "$mode" = "CUSTOM" ] && ok "サブネットを自分で決めるモード（custom）" || ng "サブネットが自動で作られるモード（$mode）"

# 1. アプリのサブネット：東京にあり、外部 IP なしで Google の API を使える
pga=$(gcloud compute networks subnets describe "$NETWORK-app" --region "$REGION" --format='value(privateIpGoogleAccess)' 2>/dev/null)
[ "$pga" = "True" ] && ok "アプリのサブネットで、限定公開の Google アクセスがオン" || ng "アプリのサブネットがない、または限定公開の Google アクセスがオフ（$pga）"

# 2. 受け入れの規則を1つずつ調べる（無効にした規則は数えない）
#    一覧が取れなかったら、OK にせずに止める（調べられないものを合格にしない）
all=$(gcloud compute firewall-rules list \
  --format='value(name,network.basename(),direction,disabled,sourceRanges.list(),allowed[].map().firewall_rule().list(),targetTags.list())') \
  || { ng "受け入れの規則の一覧を取れない"; exit 1; }
open_world=""; ssh_bad=""; app_bad=""
checked=0
while IFS=$'\t' read -r name net dir disabled src allow tags; do
  [ "$net" = "$NETWORK" ] && [ "$dir" = "INGRESS" ] && [ "$disabled" = "False" ] || continue
  checked=$((checked + 1))
  sorted=$(echo "$src" | tr ',' '\n' | sort | paste -sd, -)
  case ",$src," in *",0.0.0.0/0,"*) open_world="$open_world $name";; esac
  case ",$allow," in *",tcp:22,"*|*",tcp,"*|*",all,"*) [ "$sorted" = "$IAP" ] || ssh_bad="$ssh_bad $name";; esac
  case ",$allow," in *",tcp:8080,"*) { [ "$sorted" = "$HC" ] && [ -n "$tags" ]; } || app_bad="$app_bad $name";; esac
done <<< "$all"
[ "$checked" -gt 0 ] && ok "受け入れの規則を $checked 個調べた" || ng "このネットワークの受け入れの規則が1つもない（読み取りの失敗も疑う）"
[ -z "$open_world" ] && ok "インターネット全体（0.0.0.0/0）から受け入れる規則がない" || ng "0.0.0.0/0 から受け入れる規則がある：$open_world"
[ -z "$ssh_bad" ] && ok "22番（SSH）は IAP の範囲からだけ" || ng "22番を IAP 以外からも受け入れる規則がある：$ssh_bad"
[ -z "$app_bad" ] && ok "8080番は、ヘルスチェックの範囲から、タグの付いた VM にだけ" || ng "8080番の規則が広すぎる：$app_bad"

# 3. Cloud SQL をプライベート IP で使う準備（プライベートサービスアクセス）
range=$(gcloud compute addresses list --global --filter="purpose=VPC_PEERING AND network~/$NETWORK\$" --format='value(name)')
[ -n "$range" ] && ok "プライベートサービスアクセス用の範囲がある（$range）" || ng "プライベートサービスアクセス用の範囲がない"
peer=$(gcloud services vpc-peerings list --network="$NETWORK" --format='value(peering)' 2>/dev/null)
[ -n "$peer" ] && ok "servicenetworking とのピアリングがある" || ng "servicenetworking とのピアリングがない"

exit $fail
