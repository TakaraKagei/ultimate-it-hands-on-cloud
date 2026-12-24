"""CA01-SEC-003-H2 のチェック内容（だれが、どの写真を見たかを、記録から出す）。"""

from helpers import load, load_yaml


def rec(name, identity, key, error=None, source="s3.amazonaws.com", t="2026-12-24T11:08:11Z"):
    r = {"eventSource": source, "eventName": name, "eventTime": t, "userIdentity": identity,
         "requestParameters": {"bucketName": "b", "key": key}, "sourceIPAddress": "203.0.113.5"}
    if error:
        r["errorCode"] = error
    return r


ROLE = {"type": "AssumedRole", "arn": "arn:aws:sts::111122223333:assumed-role/aoba-app/s1"}
ANON = {"type": "AWSAccount", "principalId": "", "accountId": "anonymous"}


def test_1_だれか():
    w = load("who_viewed")
    assert w.who(ROLE) == "role:aoba-app/s1", "ロールは「ロール名/セッション名」で出そう"
    assert w.who({"type": "IAMUser", "userName": "mori", "arn": "arn:aws:iam::111122223333:user/mori"}) == "user:mori"
    assert w.who(ANON) == "anonymous", "署名のないアクセスは accountId が anonymous になっている"


def test_2_写真を見たものだけ():
    w = load("who_viewed")
    vs = w.views([rec("GetObject", ROLE, "photos/a", t="2026-12-24T11:09:00Z"),
                  rec("PutObject", ROLE, "photos/b"),
                  rec("GetObject", ANON, "photos/a", error="AccessDenied", t="2026-12-24T11:08:00Z"),
                  rec("Decrypt", ROLE, None, source="kms.amazonaws.com")])
    assert [v["who"] for v in vs] == ["anonymous", "role:aoba-app/s1"], "GetObject だけを、時刻の順に"
    assert vs[0]["ok"] is False and vs[0]["error"] == "AccessDenied", "断られたものも残そう（だれかが見ようとした）"


def test_3_まとめ():
    w = load("who_viewed")
    vs = w.views([rec("GetObject", ROLE, "photos/a"), rec("GetObject", ROLE, "photos/a"), rec("GetObject", ROLE, "photos/b"),
                  rec("GetObject", ANON, "photos/a", error="AccessDenied")])
    s = w.summary(vs)
    assert s["role:aoba-app/s1"] == {"photos": 2, "ok": 3, "denied": 0}
    assert s["anonymous"] == {"photos": 1, "ok": 0, "denied": 1}


def test_4_結果():
    r = load_yaml("results.yml")
    assert r["detection"]["latency_seconds"] < 60, "危ない操作は、数秒〜数十秒で届いた"
    assert set(r["detection"]["matched"]) >= {"PutBucketPolicy", "PutKeyPolicy"}
    assert r["access_analyzer"]["finding_seconds"] > 0 and r["access_analyzer"]["resolved_seconds"] > 0
    assert r["trail"]["log_file_validation"] is True
    assert any(x["who"] == "anonymous" and x["denied"] >= 1 for x in r["who_viewed"]), "署名のないアクセスが断られたことを記録から確かめよう"
