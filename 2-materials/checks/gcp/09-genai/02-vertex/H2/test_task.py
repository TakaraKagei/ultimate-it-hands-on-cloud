"""CG01-GENAI-002-H2 のチェック内容（検索を条の単位で測り、結果をまとめる）。"""

from helpers import load, load_yaml, use_prior


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_条の単位で数える():
    use_prior(("02-vertex", "CG01-GENAI-002"), ("01-requirements", "CG01-GENAI-001"))
    m = load("measure")
    qs = [{"id": "q1", "chunks": ["a#2"]}, {"id": "q2", "chunks": ["b#1", "c#3"]}]
    results = {"q1": ["a#1", "a#2"], "q2": ["x#1", "c#3"]}
    assert m.chunk_hit_rate(results, qs, 2) == (100.0, []), "上位 k 件に、chunks のどれかが入れば当たり"
    assert m.chunk_hit_rate(results, qs, 1) == (0.0, ["q1", "q2"]), "外れた質問の id も返そう"


def test_2_第1条を足す前と後():
    r = load_yaml("results.yml").get("retrieval") or {}
    b, a = r.get("before_scope") or {}, r.get("after_scope") or {}
    assert all(num(x.get(k)) for x in (b, a) for k in ("hit_at_4", "hit_at_6")), "足す前と後の、上位4件・6件の正解率"
    assert a["hit_at_4"] >= b["hit_at_4"], "第1条を足して、上位4件の正解率は上がった？"
    assert num(r.get("top_k")), "測った結果から決めた top_k"
    assert num(r.get("search_ms_median")), "検索1回の時間"


def test_3_答えの費用と速さ():
    a = load_yaml("results.yml").get("answers") or {}
    for k in ("avg_input_tokens", "avg_output_tokens", "avg_thinking_tokens", "latency_ms_median",
              "cost_per_question_usd", "month_usd"):
        assert num(a.get(k)), f"answers.{k} を測って書こう"
    d = a.get("default_thinking") or {}
    assert num(d.get("avg_thinking_tokens")) and d["avg_thinking_tokens"] > a["avg_thinking_tokens"], \
        "thinkingConfig を付けないときと比べよう"


def test_4_気づいたこと():
    o = load_yaml("results.yml").get("observations") or []
    assert len(o) >= 2, "答えを読んで気づいたことを、2つ以上"
