"""CG01-SEC-002-H2 のチェック内容（変える時期の知らせを受けて、新しい版を作る）。"""

from helpers import load, load_yaml


class FakeSecret:
    def __init__(self, versions):
        self.v = dict(versions)

    def versions(self):
        return list(self.v.items())

    def add(self, value):
        assert value.startswith('{"api_key": "sk-'), "新しい値は JSON で、sk- で始まるように"
        n = str(max(int(k) for k in self.v) + 1)
        self.v[n] = "ENABLED"
        return n

    def disable(self, n):
        self.v[n] = "DISABLED"


def test_1_知らせの種類():
    r = load("rotator")
    assert r.plan("SECRET_VERSION_ADD", [("1", "ENABLED")]) == (False, []), "SECRET_ROTATE のときだけ新しい版を作る"
    assert r.plan("TOPIC_CONFIGURED", []) == (False, [])


def test_2_古い版を無効にする():
    r = load("rotator")
    add, off = r.plan("SECRET_ROTATE", [("3", "enabled"), ("2", "ENABLED"), ("1", "DISABLED")])
    assert add and off == ["2"], "新しい版と1つ前の版（3）だけを有効に。状態の大文字・小文字は気にしない"
    add, off = r.plan("SECRET_ROTATE", [("1", "ENABLED")])
    assert add and off == [], "1つしかなければ、無効にしない（キャッシュしているアプリが使っている）"


def test_3_処理():
    r = load("rotator")
    s = FakeSecret({"1": "ENABLED", "2": "ENABLED"})
    done = r.handle({"eventType": "SECRET_ROTATE"}, s)
    assert done["added"] == "3" and done["disabled"] == ["1"]
    assert s.v == {"1": "DISABLED", "2": "ENABLED", "3": "ENABLED"}


def test_4_結果():
    res = load_yaml("results.yml")
    a = res["access"]
    assert a["viewer_get"] == "OK", "Google Cloud では、鍵の権限がなくても読めた（復号するのはサービスエージェント）"
    assert a["key_admin_encrypt"] == "PERMISSION_DENIED" and a["anonymous_get"] == 403
    assert res["key_disable"]["app_get_failed_after_seconds"] > 0, "鍵を無効にすると、だれも読めなくなった"
    assert res["rotation"]["secret"]["notice"] == "SECRET_ROTATE"
