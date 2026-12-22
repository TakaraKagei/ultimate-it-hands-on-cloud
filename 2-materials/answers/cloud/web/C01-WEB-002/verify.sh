#!/bin/sh
# 防災情報サイトが、設計どおりに配られているかを、外から確かめる（読むだけ・費用はほぼかからない）。
#
#   DOMAIN=d111111abcdef8.cloudfront.net BUCKET=uitho-minato-site-xxxxxx ./verify.sh

fail=0
ok() { echo "OK  $1"; }
ng() { echo "NG  $1"; fail=1; }

# 1. CloudFront から HTTPS で見られる
code=$(curl -s -o /dev/null -w '%{http_code}' "https://$DOMAIN/")
[ "$code" = "200" ] && ok "HTTPS でトップページが見られる（$code）" || ng "HTTPS でトップページが見られない（$code）"

# 2. HTTP で来たら、HTTPS に転送される
loc=$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' "http://$DOMAIN/shelters.html")
case "$loc" in
  "301 https://"*) ok "HTTP は HTTPS に転送される（$loc）" ;;
  *) ng "HTTP が HTTPS に転送されない（$loc）" ;;
esac

# 3. S3 には直接つながらない（オリジンは非公開）
code=$(curl -s -o /dev/null -w '%{http_code}' "https://$BUCKET.s3.ap-northeast-1.amazonaws.com/index.html")
[ "$code" = "403" ] && ok "S3 に直接つなぐと拒否される（$code）" || ng "S3 に直接つながってしまう（$code）"

# 4. 何度か見ると、エッジのキャッシュから返る
hit=""
for i in 1 2 3 4 5; do
  if curl -sI "https://$DOMAIN/shelters.html" | grep -qi '^x-cache: Hit'; then hit=yes; break; fi
  sleep 1
done
[ -n "$hit" ] && ok "キャッシュから返る（x-cache: Hit）" || ng "キャッシュから返らない（x-cache: Hit が出ない）"

# 5. CSS が、正しい種類（Content-Type）で配られる
type=$(curl -sI "https://$DOMAIN/css/style.v1.css" | grep -i '^content-type' | tr -d '\r')
case "$type" in
  *text/css*) ok "CSS の Content-Type が正しい（$type）" ;;
  *) ng "CSS の Content-Type が違う（$type）" ;;
esac

exit $fail
