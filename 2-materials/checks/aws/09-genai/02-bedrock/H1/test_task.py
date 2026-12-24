"""CA01-GENAI-002-H1 のチェック内容（Bedrock と S3 Vectors で作る RAG）。

クラウドを呼ばずに確かめられるところ（スクリプトの中身、プロンプトの組み立て）を確かめる。
"""

import os
import re
import sys
import types

from helpers import read, use_prior


def test_1_索引を作る():
    s = read("setup.sh")
    assert "create-vector-bucket" in s and "create-index" in s, "ベクトルバケットと索引を作ろう"
    assert re.search(r"--dimension\s+1024", s), "Titan Text Embeddings V2 に合わせて 1024次元"
    assert re.search(r"--distance-metric\s+cosine", s), "長さ1のベクトルを、cosine で比べる"
    assert "nonFilterableMetadataKeys" in s and "text" in s, "本文（text）は、絞り込めない項目にしよう"
    assert "uitho-cloud" in s, "タグ project=uitho-cloud を付けよう"


def test_2_埋め込んで入れる():
    s = read("index.py")
    assert "amazon.titan-embed-text-v2:0" in s, "埋め込みは Titan Text Embeddings V2"
    assert re.search(r"[\"']normalize[\"']\s*:\s*True", s), "normalize を True にして、長さ1のベクトルにしよう"
    assert "put_vectors" in s, "S3 Vectors に入れよう（put_vectors）"
    assert "delete_vectors" in s, "もうない条（消した条・古い版）を、索引から消そう"
    assert "def add_scope" in s, "add_scope：各規程の第1条の1文目を、ほかの条にも入れよう"


def fake_boto3():
    m = types.ModuleType("boto3")
    m.client = lambda *a, **k: None
    return m


def load_with_fake(name):
    sys.modules["boto3"] = fake_boto3()
    use_prior(("01-requirements", "CA01-GENAI-001"))
    from helpers import load
    try:
        return load(name)
    finally:
        del sys.modules["boto3"]


def test_3_第1条を足す():
    m = load_with_fake("index")
    chunks = [
        {"id": "08_hanbouki#1", "doc": "08_hanbouki.md", "text": "特例 第1条（期間）\nこの特例は、2月に適用する。ほかの文。"},
        {"id": "08_hanbouki#2", "doc": "08_hanbouki.md", "text": "特例 第2条（勤務時間）\n8時30分から。"},
        {"id": "03_keihi#2", "doc": "03_keihi.md", "text": "経費 第2条（期限）\n翌月10日まで。"},
    ]
    out = {c["id"]: c["text"] for c in m.add_scope(chunks)}
    assert out["08_hanbouki#2"].startswith("特例 第2条（勤務時間）\n"), "見出しの行は、そのまま先頭に"
    assert "この特例は、2月に適用する。" in out["08_hanbouki#2"], "第1条の1文目を足そう"
    assert "ほかの文" not in out["08_hanbouki#2"], "足すのは1文目だけ"
    assert out["03_keihi#2"] == chunks[2]["text"], "第1条のない規程は、そのまま"


def test_4_プロンプトを組み立てる():
    os.environ.setdefault("VECTOR_BUCKET", "test")
    m = load_with_fake("ask")
    s = read("ask.py")
    assert "jp.amazon.nova-2-lite-v1:0" in s, "回答は、日本の中で動かす推論プロファイル jp.amazon.nova-2-lite-v1:0 で"
    assert "query_vectors" in s and "converse" in s, "query_vectors で探し、converse で答えを作ろう"
    hits = [{"id": "02_zaitaku#2", "effective": "2025-10-01", "text": "在宅勤務規程 第2条（日数）\n週3日まで。"}]
    system, messages = m.build_prompt("6月は週何日？", hits)
    sys_text = " ".join(x["text"] for x in system)
    user = messages[0]["content"][0]["text"]
    assert "在宅勤務規程 第2条（日数）" in user and "6月は週何日？" in user, "メッセージに、規程のかたまりと質問を入れよう"
    assert "根拠" in sys_text, "システムプロンプトで、根拠の示し方を決めよう"
    assert "総務" in sys_text, "書いていないときの答え方（総務へ案内）"
    assert "個人情報" in sys_text or "給与" in sys_text, "答えない話題（ほかの職員の個人情報）"
    assert "税" in sys_text, "答えない話題（顧客の税金の相談）"
    assert m.TOP_K >= 6, "第1条を足しても上位4件では1問外れた。上位6件にしよう"
