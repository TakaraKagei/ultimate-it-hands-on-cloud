"""CG01-GENAI-002-H1 のチェック内容（BigQuery で埋め込み・検索し、Gemini で答える）。"""

from helpers import load, read, use_prior


def mods():
    use_prior(("01-requirements", "CG01-GENAI-001"))
    return load("index"), load("ask")


def test_1_準備():
    s = read("setup.sh")
    assert "asia-northeast1" in s, "データセットと接続は東京（asia-northeast1）に作ろう"
    assert "project:uitho-cloud" in s, "データセットにラベル project=uitho-cloud を付けよう"
    assert "CLOUD_RESOURCE" in s, "Vertex AI を呼ぶ接続（CLOUD_RESOURCE）を作ろう"
    assert "roles/aiplatform.user" in s, "接続のサービスアカウントに、Vertex AI を使う権限を渡そう"
    assert "gemini-embedding-001" in s and "REMOTE WITH CONNECTION" in s, "埋め込みのリモートモデルを作ろう"


def test_2_第1条を足す():
    index, _ = mods()
    chunks = [
        {"id": "08_hanbouki#1", "doc": "08_hanbouki.md", "text": "繁忙期の勤務の特例 第1条（対象）\nこの特例は、2月1日から3月15日まで適用する。対象は全職員。"},
        {"id": "08_hanbouki#2", "doc": "08_hanbouki.md", "text": "繁忙期の勤務の特例 第2条（勤務時間）\n8時30分から。"},
    ]
    out = index.add_scope(chunks)
    assert out[0]["text"] == chunks[0]["text"], "第1条そのものは変えない"
    assert out[1]["text"] == "繁忙期の勤務の特例 第2条（勤務時間）\n（この特例は、2月1日から3月15日まで適用する。）\n8時30分から。", \
        "第1条の1文目を、見出しの次の行に「（…）」で足そう"


def test_3_埋め込みと検索のSQL():
    index, ask = mods()
    e = index.embed_sql("p")
    assert "ML.GENERATE_EMBEDDING" in e and "RETRIEVAL_DOCUMENT" in e, "規程は RETRIEVAL_DOCUMENT で埋め込もう"
    assert "768" in e and "content" in e, "768次元。埋め込む列の名前は content にしよう"
    s = ask.search_sql("p", 4)
    assert "VECTOR_SEARCH" in s and "RETRIEVAL_QUERY" in s, "質問は RETRIEVAL_QUERY で埋め込んで、VECTOR_SEARCH で探そう"
    assert "768" in s, "質問も、規程と同じ次元（768）で埋め込もう"
    assert "@q" in s, "質問は、SQL に文字としてつなげず、パラメータ（@q）で渡そう"
    assert "COSINE" in s, "距離は COSINE で比べよう"


def test_4_回答の本体():
    _, ask = mods()
    hits = [{"id": "02_zaitaku#2", "effective": "2025-10-01", "text": "在宅勤務規程 第2条（日数）\n週3日まで。"}]
    b = ask.build_request("6月は週何日？", hits)
    assert "systemInstruction" in b, "答え方の決まりは systemInstruction に入れよう"
    t = b["contents"][0]["parts"][0]["text"]
    assert "在宅勤務規程 第2条" in t and "6月は週何日？" in t, "contents に規程と質問を入れよう"
    assert t.index("在宅勤務規程") < t.index("6月は週何日？"), "規程のあとに質問を置こう"
    g = b.get("generationConfig", {})
    assert g.get("temperature") == 0, "temperature は 0 にしよう"
    assert "thinkingConfig" in g, "考える量（thinkingConfig）を決めよう。考える分も料金に入る"
    assert ask.CHAT_MODEL == "gemini-3.5-flash", "回答のモデルは gemini-3.5-flash"
