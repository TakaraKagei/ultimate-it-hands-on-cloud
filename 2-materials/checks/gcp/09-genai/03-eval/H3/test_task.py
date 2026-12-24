"""CG01-GENAI-003-H3 のチェック内容（評価の結果と、本番に出す判断）。"""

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


def test_2_プログラムで確かめること():
    s = r().get("structured") or {}
    assert set(s.get("kind_values") or []) == {"answer", "unknown", "refuse"}, "kind の値"
    assert len(s.get("checked_by_program") or []) >= 2, "モデルに任せず、プログラムで確かめること（2つ以上）"
    lat = s.get("latency_ms_median") or []
    assert len(lat) == 2 and all(num(x) for x in lat), "02の答え方と、構造化出力の待ち時間"


def test_3_調整に使っていない質問():
    h = r().get("holdout") or {}
    assert num(h.get("asked")) and h["asked"] >= 3, "調整に使っていない質問で、確かめよう（3問以上）"
    assert num(h.get("problems")), "そのうち、問題のあった数"


def test_4_本番に出す判断():
    d = r().get("decision") or {}
    assert d.get("data_residency"), "どこで処理するかを、お客さまの要件と照らそう"
    assert len(d.get("next") or []) >= 2, "これから続けること（2つ以上）"
