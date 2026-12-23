"""CG01-WEB-002-H1 のチェック内容（配信を外から確かめるスクリプト）。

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
    return [line for line in code().splitlines() if "curl" in line]


def test_1_HTTPSで見られることを確かめる():
    lines = [l for l in curl_lines() if re.search(r'https://\$\{?IP', l)]
    assert lines, "curl で https://$IP/ にアクセスしよう（IPアドレスは環境変数 IP で受け取る）"
    assert any(re.search(r"\s-\w*k", l) for l in lines), "練習は自己署名の証明書なので、curl に -k を付けよう"
    assert re.search(r"%\{http_code\}", text()) and "200" in text(), "curl の -w '%{http_code}' で、状態コードが 200 かを確かめよう"


def test_2_HTTPからHTTPSへの転送を確かめる():
    lines = [l for l in curl_lines() if re.search(r'http://\$\{?IP', l)]
    assert lines, "curl で http://$IP/... にもアクセスして、転送されるかを確かめよう"
    assert "301" in text(), "HTTP で来たときは 301（恒久的な転送）になるはず"
    assert re.search(r"redirect_url|[Ll]ocation", text()), "転送先が https:// かを、%{redirect_url} か Location ヘッダーで確かめよう"


def test_3_バケットに直接つながらないことを確かめる():
    lines = [l for l in curl_lines() if "storage.googleapis.com" in l and re.search(r"\$\{?BUCKET", l)]
    assert lines, "curl で https://storage.googleapis.com/$BUCKET/... に直接つないでみよう"
    assert "403" in text(), "バケットが非公開なら、直接つなぐと 403 になるはず"


def test_4_キャッシュから返ることを確かめる():
    t = code()
    assert re.search(r"\bage\b", t, re.I), "キャッシュから返ると付く age ヘッダーを見よう"
    assert re.search(r"\bfor\b|\bwhile\b", t), "最初はキャッシュにない。何回か繰り返して確かめよう（for など）"
    lines = [l for l in curl_lines() if "shelters" in l and re.search(r"\bage\b", l, re.I)]
    assert lines and all(not re.search(r"\s-\w*I\b", l) for l in lines), \
        "HEAD（curl -I）だけでは、Cloud CDN のキャッシュに入らない。GET で取り、-D - でヘッダーを見よう"


def test_5_結果が分かり誤りで止まる():
    t = text()
    assert re.search(r"text/css", t), "CSS が Content-Type: text/css で配られるかも確かめよう"
    assert re.search(r"\bexit\s+(\$\w+|1)", t), "1つでも NG があったら、0 以外の終了コードで終わろう（exit $fail など）"
    assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", code()), "IPアドレスをスクリプトに書かない。環境変数 IP で受け取ろう"
    assert not re.search(r"uitho-minato-site-[0-9a-f]{6}", code()), "バケットの名前をスクリプトに書かない。環境変数 BUCKET で受け取ろう"
