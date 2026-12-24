"""CG01-SEC-003-H2 のチェック内容（だれが、どの写真を見たかを、監査ログから出す）。"""

from helpers import load, load_yaml

B = "aoba-photos-example"


def entry(method, email, obj, code=0, t="2026-12-24T12:14:56Z", bucket=B):
    p = {"methodName": method, "resourceName": f"projects/_/buckets/{bucket}/objects/{obj}",
         "authenticationInfo": {"principalEmail": email} if email else {}}
    if code:
        p["status"] = {"code": code}
    return {"timestamp": t, "protoPayload": p}


def test_1_だれか():
    w = load("who_viewed")
    assert w.who({"principalEmail": "aoba-app@aoba-clinic-xxxxxx.iam.gserviceaccount.com"}) == "sa:aoba-app"
    assert w.who({"principalEmail": "mori@example.com"}) == "user:mori"
    assert w.who({}) == "anonymous", "名前がないのは、だれか分からないアクセス"


def test_2_写真を見たものだけ():
    w = load("who_viewed")
    vs = w.views([entry("storage.objects.get", "mori@example.com", "photos/a", t="2026-12-24T12:15:00Z"),
                  entry("storage.objects.get", None, "photos/a", code=7, t="2026-12-24T12:14:00Z"),
                  entry("storage.objects.list", "mori@example.com", "photos/a"),
                  entry("storage.objects.get", "mori@example.com", "x", bucket="other")], B)
    assert [v["who"] for v in vs] == ["anonymous", "user:mori"], "写真のバケットの objects.get だけを、時刻の順に"
    assert vs[0]["ok"] is False and vs[0]["code"] == 7, "断られたもの（PERMISSION_DENIED は 7）も残そう"


def test_3_まとめ():
    w = load("who_viewed")
    s = w.summary(w.views([entry("storage.objects.get", "mori@example.com", "photos/a"),
                           entry("storage.objects.get", "mori@example.com", "photos/b"),
                           entry("storage.objects.get", None, "photos/a", code=7)], B))
    assert s["user:mori"] == {"photos": 2, "ok": 2, "denied": 0} and s["anonymous"] == {"photos": 1, "ok": 0, "denied": 1}


def test_4_結果():
    r = load_yaml("results.yml")
    assert r["data_access"]["kms_decrypt_by"] == "Cloud Storage のサービスエージェント", \
        "鍵を使った記録は、読んだ人ではなく、サービスエージェントの名前で残った"
    assert any(x["who"] == "anonymous" and x["denied"] >= 1 for x in r["who_viewed"])
    assert "alerts" in r and "not_enabled_in_this_course" in r
