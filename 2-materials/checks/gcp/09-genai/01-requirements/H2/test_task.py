"""CG01-GENAI-001-H2 のチェック内容（規程を条ごとに分け、キーワード検索のベースラインを測る）。"""

from helpers import WORKSPACE, load

DATA = WORKSPACE / "gcp" / "09-genai" / "data"


def c():
    return load("chunk")


def test_1_privateとarchiveを読まない():
    docs = c().load_docs(DATA / "rules")
    names = {d["doc"] for d in docs}
    assert len(docs) == 8, "rules の直下の8つの規程だけを読もう"
    assert not any("kyuyo" in n or "kinkyu" in n or "2024" in n for n in names), "private/ と archive/ は読まない"
    keihi = [d for d in docs if d["doc"] == "03_keihi.md"][0]
    assert keihi["effective"] == "2026-04-01", "施行日（改定日）を YYYY-MM-DD で取り出そう"


def test_2_条ごとに分ける():
    chunks = c().chunk_all(DATA / "rules")
    assert len(chunks) == 38, f"8つの規程の条は、合わせて38個（いまは{len(chunks)}個）"
    z = [x for x in chunks if x["id"] == "02_zaitaku#2"]
    assert z, "id は「ファイル名から .md を除いたもの#条の番号」（例：02_zaitaku#2）"
    z = z[0]
    assert z["text"].startswith("在宅勤務規程 第2条（日数）"), "かたまりの先頭に、規程の名前と条を入れよう"
    assert "1週間に3日まで" in z["text"] and "第3条" not in z["text"], "1つのかたまりには、1つの条だけ"


def test_3_キーワード検索():
    m = c()
    chunks = m.chunk_all(DATA / "rules")
    top = m.keyword_search(chunks, "在宅勤務の手当", k=2)
    assert len(top) == 2, "上位 k 件を返そう"
    assert top[0]["id"] == "02_zaitaku#5", "「在宅勤務の手当」なら、在宅勤務規程 第5条がいちばん上"


def test_4_ベースラインを測る():
    m = c()
    chunks = m.chunk_all(DATA / "rules")
    rate, misses = m.hit_rate(chunks, DATA / "eval.yml", k=3)
    assert rate == 75.0, f"上位3件の正解率は75.0%になるはず（いまは{rate}%）"
    assert set(misses) == {"q03", "q12", "q14", "q15"}, "外れた質問の id も返そう"
