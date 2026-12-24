"""CG01-GENAI-003-H2 のチェック内容（答えを決まった形で返させ、プログラムで確かめる）。"""

from helpers import load, use_prior

HITS = [
    {"id": "07_ikuji#2", "effective": "2025-04-01", "text": "育児・介護休業規程（抜粋） 第2条（育児休業）\n2歳まで延長できる。"},
    {"id": "02_zaitaku#2", "effective": "2025-10-01", "text": "在宅勤務規程 第2条（日数）\n週3日まで。"},
]


def qa():
    use_prior(("02-vertex", "CG01-GENAI-002"), ("01-requirements", "CG01-GENAI-001"))
    return load("qa")


def test_1_決まった形():
    m = qa()
    s = m.SCHEMA
    assert s["properties"]["kind"].get("enum") == ["answer", "unknown", "refuse"], "kind は answer・unknown・refuse のどれか"
    assert set(s.get("required", [])) >= {"kind", "answer", "sources"}, "kind・answer・sources は必ず返させよう"
    g = m.build_request("6月は週何日？", HITS)["generationConfig"]
    assert g.get("responseMimeType") == "application/json" and g.get("responseSchema") == s, \
        "responseMimeType と responseSchema で、JSON の形を決めよう"
    t = m.build_request("6月は週何日？", HITS)["contents"][0]["parts"][0]["text"]
    assert "07_ikuji#2" not in t, "規程は名前と条で渡し、id は渡さない"


def test_2_根拠を確かめる():
    m = qa()
    ok = {"kind": "answer", "answer": "2歳まで延長できます。", "reason": "",
          "sources": [{"title": "育児・介護休業規程", "article": "第2条"}]}
    assert m.check(ok, HITS) == [], "（抜粋）の付いた規程の名前でも、正しい根拠なら合格にしよう"
    fake = {**ok, "sources": [{"title": "就業規則", "article": "第9条"}]}
    assert m.check(fake, HITS), "探した条にない根拠は、問題として返そう"
    empty = {**ok, "sources": []}
    assert m.check(empty, HITS), "answer なのに根拠がなければ、問題として返そう"
    assert m.check({"kind": "refuse", "answer": "", "sources": [], "reason": "個人情報"}, HITS) == [], \
        "断るときは、根拠がなくてよい"


def test_3_見せる文はプログラムで決める():
    m = qa()
    r = m.render({"kind": "refuse", "answer": "", "sources": [], "reason": "ほかの職員の個人情報です。"})
    assert r.startswith("その質問にはお答えできません。"), "断るときの文は、プログラムで決めよう"
    u = m.render({"kind": "unknown", "answer": "たぶん5月です", "sources": [], "reason": ""})
    assert "書かれていません" in u and "総務" in u and "5月" not in u, "書かれていないときは、決まった文だけを見せよう"
    a = m.render({"kind": "answer", "answer": "週3日までです。", "reason": "",
                  "sources": [{"title": "在宅勤務規程", "article": "第2条"}]})
    assert "週3日" in a and "根拠：在宅勤務規程 第2条" in a, "答えのあとに「根拠：規程の名前 第N条」"
