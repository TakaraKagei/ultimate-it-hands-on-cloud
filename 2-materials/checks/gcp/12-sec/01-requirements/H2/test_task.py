"""CG01-SEC-001-H2 のチェック内容（IAM ポリシーとサービスアカウントの鍵の、危ない許可を見つける）。"""

import json
from datetime import date

from helpers import WORKSPACE, load

DATA = WORKSPACE / "gcp" / "12-sec" / "data"


def rules(b):
    return {(s, r) for s, r, _, _ in load("review_iam").review_binding(b)}


def test_1_公開と基本ロール():
    assert ("high", "PUBLIC") in rules({"role": "roles/storage.objectViewer", "members": ["allUsers"]}), "allUsers はインターネットのだれでも"
    assert ("high", "PUBLIC") in rules({"role": "roles/run.invoker", "members": ["allAuthenticatedUsers"]}), "allAuthenticatedUsers も、Google アカウントを持つだれでも"
    assert ("high", "BASIC_ROLE") in rules({"role": "roles/owner", "members": ["user:a@example.com"]}), "owner は広すぎる"
    assert ("medium", "BASIC_ROLE") in rules({"role": "roles/viewer", "members": ["group:g@example.com"]}), "viewer も広いが、medium"


def test_2_サービスアカウント():
    assert ("high", "SA_BASIC_ROLE") in rules({"role": "roles/editor", "members": ["serviceAccount:app@p.iam.gserviceaccount.com"]}), \
        "アプリのアカウントに editor は、乗っ取られたときの被害が大きい"
    assert ("medium", "SA_IMPERSONATION") in rules({"role": "roles/iam.serviceAccountUser", "members": ["user:a@example.com"]})
    assert rules({"role": "roles/datastore.viewer", "members": ["group:r@example.com"]}) == set(), "仕事に合う定義済みのロールは問題なし"


def test_3_鍵ファイル():
    i = load("review_iam")
    keys = [{"serviceAccount": "a", "keyType": "USER_MANAGED", "validAfterTime": "2027-01-01T00:00:00Z"},
            {"serviceAccount": "b", "keyType": "USER_MANAGED", "validAfterTime": "2027-09-01T00:00:00Z"},
            {"serviceAccount": "c", "keyType": "SYSTEM_MANAGED", "validAfterTime": "2020-01-01T00:00:00Z"}]
    f = {x["who"]: x["severity"] for x in i.review_keys(keys, date(2027, 9, 15))}
    assert f == {"a": "high", "b": "medium"}, "利用者が作った鍵だけを見る。90日より古ければ high（Google が管理する鍵は対象外）"


def test_4_クリニックのポリシー():
    i = load("review_iam")
    found = i.review_policy(json.loads((DATA / "iam-policy.json").read_text()))
    high = sorted((f["rule"], f["who"].split(":")[0]) for f in found if f["severity"] == "high")
    assert high == [("BASIC_ROLE", "user"), ("BASIC_ROLE", "user"), ("PUBLIC", "allUsers"), ("SA_BASIC_ROLE", "serviceAccount")], \
        "data/iam-policy.json の high は4つ（owner の2人、allUsers、アプリの editor）"
    assert not any("aoba-backup" in f["who"] for f in found), "条件付きで、作るだけの役割（バックアップ）は問題なし"
