"""CA01-SEC-002-H2 のチェック内容（アプリから使い、だれが何をできるかを確かめる）。"""

import json
import os

from helpers import TARGET, load, load_yaml


class FakeSecrets:
    def __init__(self):
        self.version, self.calls = "v1", 0

    def get_secret_value(self, SecretId):
        self.calls += 1
        return {"SecretString": json.dumps({"api_key": "sk-" + self.version}), "VersionId": self.version}


def app():
    os.environ.setdefault("AWS_DEFAULT_REGION", "ap-northeast-1")
    # 署名付きURLは手元で計算するだけなので、仮の認証情報で作れる（AWS には接続しない）
    os.environ.setdefault("AWS_ACCESS_KEY_ID", "test")
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "test")
    os.environ.update(SECRET_ID="s", CACHE_SECS="300", BUCKET="b", TABLE="t")
    a = load("app", TARGET / "app")
    a.sm = FakeSecrets()
    return a


def test_1_秘密の値のキャッシュ():
    a = app()
    _, v1, cached = a.sms_key(now=1000.0)
    assert (v1, cached) == ("v1", False), "最初は Secrets Manager から読む"
    a.sm.version = "v2"
    _, v, cached = a.sms_key(now=1200.0)
    assert (v, cached) == ("v1", True), "CACHE_SECS のあいだは、覚えた値を使う（読みに行かない）"
    _, v, cached = a.sms_key(now=1301.0)
    assert (v, cached) == ("v2", False), "CACHE_SECS を過ぎたら、読み直して新しい版を使う"
    assert a.sm.calls == 2


def test_2_値を返さない():
    a = app()
    r = a.handler({"action": "sms_key"}, None)
    assert "api_key" not in json.dumps(r) and "sk-" not in json.dumps(r), "秘密の値そのものを、返したりログに出したりしない"
    assert r.get("looks_valid") is True


def test_3_署名付きURL():
    a = app()
    url = a.handler({"action": "photo_url", "key": "photos/x.txt", "expires": 60}, None)["url"]
    assert "s3.ap-northeast-1.amazonaws.com" in url, "リージョンの入口で署名しよう（s3.amazonaws.com だと 400 になった）"
    assert "X-Amz-Expires=60" in url, "期限を付けよう"


def test_4_結果():
    r = load_yaml("results.yml")
    acc = r["access"]
    assert acc["no_key_reader_get"] == "AccessDenied", "S3 の権限があっても、鍵を使えなければ読めない"
    assert acc["key_admin_encrypt"] == "AccessDeniedException", "鍵を管理する人は、暗号化できない"
    assert acc["anonymous_get"] == 403 and acc["expired_presigned_get"] == 403
    assert r["encryption"]["object"]["key_is_ours"] is True and r["encryption"]["table"]["key_is_ours"] is True
    assert r["rotation"]["secret"]["previous_kept"] is True, "前の版（AWSPREVIOUS）が残ることを確かめよう"
