"""CA01-WEB-002-H1 のチェック内容（配信を外から確かめるスクリプト）。

クラウドにはつながず、スクリプトの書き方を読み取って確かめる。
"""

import re

from helpers import read


def text():
    return read("verify.sh")


def code():
    """コメントを除いた中身。"""
    return "\n".join(l for l in text().splitlines() if not l.lstrip().startswith("#"))


def curl_lines():
    return [line for line in text().splitlines() if "curl" in line and not line.lstrip().startswith("#")]


def test_1_HTTPSで見られることを確かめる():
    lines = [l for l in curl_lines() if re.search(r'https://\$\{?DOMAIN', l)]
    assert lines, "curl で https://$DOMAIN/ にアクセスしよう（ドメインは環境変数 DOMAIN で受け取る）"
    assert re.search(r"%\{http_code\}", text()), "curl の -w '%{http_code}' で、状態コードを取り出そう"
    assert "200" in text(), "状態コードが 200 かを確かめよう"


def test_2_HTTPからHTTPSへの転送を確かめる():
    lines = [l for l in curl_lines() if re.search(r'http://\$\{?DOMAIN', l)]
    assert lines, "curl で http://$DOMAIN/... にもアクセスして、転送されるかを確かめよう"
    assert "301" in text(), "HTTP で来たときは 301（恒久的な転送）になるはず"
    assert re.search(r"redirect_url|[Ll]ocation", text()), "転送先が https:// かを、%{redirect_url} か Location ヘッダーで確かめよう"


def test_3_S3に直接つながらないことを確かめる():
    lines = [l for l in curl_lines() if "s3" in l and "amazonaws.com" in l and re.search(r"\$\{?BUCKET", l)]
    assert lines, "curl で S3 のアドレス（https://$BUCKET.s3.ap-northeast-1.amazonaws.com/...）に直接つないでみよう"
    assert "403" in text(), "オリジンが非公開なら、S3 に直接つなぐと 403 になるはず"


def test_4_キャッシュから返ることを確かめる():
    t = text()
    assert re.search(r"x-cache", t, re.I), "レスポンスヘッダーの x-cache を見よう（curl -sI）"
    assert re.search(r"Hit", t), "x-cache が Hit になるか（エッジのキャッシュから返ったか）を確かめよう"
    assert re.search(r"\bfor\b|\bwhile\b", t), "最初の数回は Miss のことがある。何回か繰り返して確かめよう（for など）"


def test_5_結果が分かり誤りで止まる():
    t = text()
    assert re.search(r"text/css", t), "CSS が Content-Type: text/css で配られるかも確かめよう"
    assert re.search(r"\bexit\s+(\$\w+|1)", t), "1つでも NG があったら、0 以外の終了コードで終わろう（exit $fail など）"
    assert not re.search(r"\bd[a-z0-9]{12,14}\.cloudfront\.net", code()), "CloudFront のドメインをスクリプトに書かない。環境変数 DOMAIN で受け取ろう"
    assert not re.search(r"uitho-minato-site-[0-9a-f]{6}", code()), "バケットの名前をスクリプトに書かない。環境変数 BUCKET で受け取ろう"
