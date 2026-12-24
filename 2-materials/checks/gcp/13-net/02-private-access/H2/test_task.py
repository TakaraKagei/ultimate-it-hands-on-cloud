"""CG01-NET-002-H2 のチェック内容（VPC の中から、どこに届くかを試す）。"""

import io
import urllib.error

from helpers import TARGET, load


def mod():
    return load("probe", TARGET / "probe")


def test_1_状態コードかTIMEOUT():
    p = mod()

    class Resp(io.BytesIO):
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def http_error(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)

    def timeout(req, timeout=0):
        raise OSError("timed out")

    original = p.urllib.request.urlopen
    try:
        p.urllib.request.urlopen = lambda req, timeout=0: Resp(b"ok")
        assert p.http_get("https://example.com/") == 200
        p.urllib.request.urlopen = http_error
        assert p.http_get("https://example.com/") == 403, "HTTPError は、状態コードを返す"
        p.urllib.request.urlopen = timeout
        assert p.http_get("https://example.com/") == "TIMEOUT", "つながらないときは TIMEOUT"
    finally:
        p.urllib.request.urlopen = original


def test_2_オブジェクトのURL():
    p = mod()
    assert p.object_url("b1", "hello.txt") == "https://storage.googleapis.com/storage/v1/b/b1/o/hello.txt?alt=media"


def test_3_限定公開のアクセスがあるとき():
    p = mod()
    seen = []

    def get(url, headers):
        seen.append((url, headers))
        return "TIMEOUT" if "example.com" in url else 200
    r = p.probe(get, "tok", "data", "outside")
    assert r == {"gcs_get_own": 200, "gcs_get_outside": 200, "internet": "TIMEOUT"}, f"結果：{r}"
    assert seen[0][1].get("Authorization") == "Bearer tok", "Storage には、メタデータサーバーのトークンを付けて呼ぼう"
    assert "Authorization" not in seen[-1][1], "インターネットの試しに、トークンを付けて送らない"


def test_4_どこにも届かないとき():
    p = mod()
    r = p.probe(lambda url, headers: "TIMEOUT", "tok", "data", "outside")
    assert set(r.values()) == {"TIMEOUT"}, f"すべて TIMEOUT になるはず：{r}"
