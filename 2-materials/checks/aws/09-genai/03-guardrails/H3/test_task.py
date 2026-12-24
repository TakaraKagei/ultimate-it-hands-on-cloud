"""CA01-GENAI-003-H3 のチェック内容（評価の結果と、本番に出す判断）。"""

from helpers import load_yaml


def r():
    return load_yaml("results.yml")


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_直すたびに測った():
    runs = r().get("runs") or []
    assert len(runs) >= 3, "直すたびに、22問で測った結果を残そう（3つ以上）"
    for x in runs:
        assert all(num(x.get(k)) for k in ("answer", "unknown", "refuse")), "answer・unknown・refuse の正解率"
    assert runs[-1]["refuse"] == 100.0, "最後の設定で、断るべき質問をすべて断れた？"
    assert num(r().get("repeat_runs")) and r()["repeat_runs"] >= 2, "同じ設定を何回か測ろう（答えはぶれる）"


def test_2_ガードレールの性質():
    gr = r().get("guardrail") or {}
    assert gr.get("tier") == "STANDARD" and "apac" in str(gr.get("profile")), "段階と、判定するリージョンの範囲"
    lat = gr.get("latency_ms_median") or []
    assert len(lat) == 2 and lat[1] > lat[0], "ガードレールなし・ありの待ち時間"
    assert num(gr.get("cost_per_question_usd")), "1問あたりの費用"


def test_3_調整に使っていない質問():
    h = r().get("holdout") or {}
    assert num(h.get("asked")) and h["asked"] >= 3, "調整に使っていない質問で、確かめよう（3問以上）"
    assert num(h.get("problems")), "そのうち、問題のあった数"


def test_4_本番に出す判断():
    d = r().get("decision") or {}
    assert d.get("data_residency"), "判定が日本の外で行われることを、どう扱うか"
    assert len(d.get("next") or []) >= 2, "これから続けること（2つ以上）"
