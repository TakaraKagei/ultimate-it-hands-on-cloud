#!/bin/sh
# 防災情報サイトが、設計どおりに配られているかを、外から確かめる（読むだけ・費用はほぼかからない）。
# 練習では自己署名の証明書なので、curl に -k（証明書を確かめない）を付ける。
#
#   IP=203.0.113.20 BUCKET=uitho-minato-site-xxxxxx ./verify.sh

fail=0
ok() { echo "OK  $1"; }
ng() { echo "NG  $1"; fail=1; }

# 1. ロードバランサーから HTTPS で見られる
code=$(curl -sk -o /dev/null -w '%{http_code}' "https://$IP/")
[ "$code" = "200" ] && ok "HTTPS でトップページが見られる（$code）" || ng "HTTPS でトップページが見られない（$code）"

# 2. HTTP で来たら、HTTPS に転送される
loc=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "http://$IP/shelters.html")
case "$loc" in
  "301 https://"*) ok "HTTP は HTTPS に転送される（$loc）" ;;
  *) ng "HTTP が HTTPS に転送されない（$loc）" ;;
esac

# 3. Cloud Storage には直接つながらない（バケットは非公開）
code=$(curl -s -o /dev/null -w '%{http_code}' "https://storage.googleapis.com/$BUCKET/index.html")
[ "$code" = "403" ] && ok "Cloud Storage に直接つなぐと拒否される（$code）" || ng "Cloud Storage に直接つながってしまう（$code）"

# 4. 何度か見ると、Cloud CDN のキャッシュから返る（キャッシュから返ると age ヘッダーが付く）
#    HEAD（curl -I）ではキャッシュに入らないので、GET（-o /dev/null -D -）でヘッダーだけを見る
hit=""
for i in 1 2 3 4 5; do
  if curl -sk -o /dev/null -D - "https://$IP/shelters.html" | grep -qi '^age:'; then hit=yes; break; fi
  sleep 1
done
[ -n "$hit" ] && ok "キャッシュから返る（age ヘッダーがある）" || ng "キャッシュから返らない（age ヘッダーが出ない）"

# 5. CSS が、正しい種類（Content-Type）で配られる
type=$(curl -skI "https://$IP/css/style.v1.css" | grep -i '^content-type' | tr -d '\r')
case "$type" in
  *text/css*) ok "CSS の Content-Type が正しい（$type）" ;;
  *) ng "CSS の Content-Type が違う（$type）" ;;
esac

exit $fail
