"""CA01-GENAI-002-H2 のチェック内容（検索を条の単位で測り、結果をまとめる）。"""

import sys
import types

from helpers import load, load_yaml, use_prior


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_条の単位で数える():
    sys.modules["boto3"] = types.ModuleType("boto3")
    sys.modules["boto3"].client = lambda *a, **k: None
    use_prior(("01-requirements", "CA01-GENAI-001"))
    try:
        m = load("measure")
    finally:
        del sys.modules["boto3"]
    qs = [{"id": "q1", "chunks": ["a#2"]}, {"id": "q2", "chunks": ["b#1", "c#3"]}]
    results = {"q1": ["a#1", "a#2"], "q2": ["x#1", "c#3"]}
    assert m.chunk_hit_rate(results, qs, 2) == (100.0, []), "上位 k 件に、chunks のどれかが入れば当たり"
    assert m.chunk_hit_rate(results, qs, 1) == (0.0, ["q1", "q2"]), "外れた質問の id も返そう"


def test_2_第1条を足す前と後():
    r = load_yaml("results.yml").get("retrieval") or {}
    assert r.get("doc_level_hit_at_4") == 100.0, "規程の単位で数えると、いくつ？"
    b, a = r.get("before_scope") or {}, r.get("after_scope") or {}
    assert b.get("hit_at_4") == 75.0, "第1条を足す前の、条の単位の上位4件"
    assert "q05" in (b.get("misses") or []), "3月のリモートワーク（q05）は、足す前に外れた"
    assert a.get("hit_at_6") == 100.0 and num(a.get("hit_at_4")), "第1条を足したあとの上位4件・6件"


def test_3_答えの費用と速さ():
    x = load_yaml("results.yml").get("answers") or {}
    for k in ("avg_input_tokens", "avg_output_tokens", "latency_ms_median", "cost_per_question_usd", "month_usd"):
        assert num(x.get(k)), f"answers.{k} を、測った値で書こう"
    assert x["month_usd"] < 20, "月3,000円（約$20）に収まった？"


def test_4_気づいたこと():
    o = load_yaml("results.yml").get("observations") or []
    assert len(o) >= 2, "observations：答えを読んで気づいたこと（2つ以上）。03 の評価で使う"
