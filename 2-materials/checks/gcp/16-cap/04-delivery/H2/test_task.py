"""CG01-CAP-004-H2 のチェック内容（片付けのあとに残っているものを探す）。gcloud の代わりに偽物の関数で確かめる。"""

from helpers import load


def mod():
    return load("leftovers")


P = "//firestore.googleapis.com/projects/demo-project/databases/"


def fake(results):
    """条件（--query=...）ごとに、決まった答えを返す偽物の gcloud。呼ばれた引数も残す。"""
    calls = []

    def run(args):
        calls.append(args)
        q = next(a for a in args if a.startswith("--query="))[len("--query="):]
        return results.get(q, [])
    run.calls = calls
    return run


def test_1_探す条件():
    qs = mod().queries("lesson=16-cap", "uitho-aoba")
    assert "labels.lesson=16-cap" in qs, "ラベルで探す"
    assert any("uitho-aoba" in q and not q.startswith("labels") for q in qs), \
        "名前でも探す（サービスアカウント・シンク・アラートのポリシーにはラベルが付かない）"


def test_2_名前を短くする():
    m = mod()
    assert m.short(P + "uitho-aoba") == "databases/uitho-aoba", "プロジェクトの部分は出さない"


def test_3_重なりを除いてまとめる():
    m = mod()
    db = {"assetType": "firestore.googleapis.com/Database", "name": P + "uitho-aoba"}
    sa = {"assetType": "iam.googleapis.com/ServiceAccount",
          "name": "//iam.googleapis.com/projects/demo-project/serviceAccounts/uitho-aoba-fn@demo-project.iam.gserviceaccount.com"}
    run = fake({"labels.lesson=16-cap": [db], "name:uitho-aoba": [db, sa]})
    out = m.find("demo-project", "lesson=16-cap", "uitho-aoba", run=run)
    assert out["firestore.googleapis.com/Database"] == ["databases/uitho-aoba"], "同じものは1回だけ"
    assert "iam.googleapis.com/ServiceAccount" in out
    assert all("--scope=projects/demo-project" in c for c in run.calls), "プロジェクトの中だけを探す"


def test_4_消せないものと空のとき():
    m = mod()
    kr = {"assetType": "cloudkms.googleapis.com/KeyRing", "name": "//cloudkms.googleapis.com/projects/demo-project/locations/x/keyRings/uitho-aoba-k"}
    assert m.find("demo-project", "lesson=16-cap", "uitho-aoba", run=fake({"name:uitho-aoba": [kr]})) == {}, \
        "KMS のキーリングは消せない種類なので、残りに数えない"
    assert m.find("demo-project", "lesson=16-cap", "uitho-aoba", run=fake({})) == {}, "なければ空"
