"""CG01-ML-003-H2 のチェック内容（結果と判断）。"""

from helpers import load_yaml


def r():
    return load_yaml("results.yml")


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_予測用のコンテナの中を調べた():
    c = r().get("serving_container") or {}
    assert "sklearn-cpu" in str(c.get("image")), "予測用のコンテナの名前"
    for k in ("python", "numpy", "scikit_learn", "joblib"):
        assert c.get(k), f"serving_container.{k}（docker run で調べた版）"
    assert str(c["numpy"]).startswith("1."), "sklearn-cpu.1-6 の NumPy は 1 系だった"


def test_2_時間と評価():
    x = r()
    runs = x.get("runs") or {}
    for k in ("build_min", "train_min", "batch_min"):
        assert num(runs.get(k)), f"runs.{k}（かかった分）"
    ev = x.get("evaluation") or {}
    for period in ("december", "january"):
        v = ev.get(period) or {}
        assert num(v.get("model")) and num(v.get("baseline")), f"evaluation.{period} の model と baseline"
        assert 5 < v["model"] < 60, "WAPE は % で書こう（0.15 ではなく 15）"


def test_3_つまずきを残した():
    t = r().get("troubles") or []
    assert t and all(i.get("symptom") and i.get("cause") and i.get("fix") for i in t), \
        "つまずいたことを、symptom・cause・fix で1つ以上"


def test_4_判断():
    x = r()
    d = x.get("decision") or {}
    assert d.get("use_version") is not None and d.get("reason"), "使う版と理由"
    assert d.get("endpoint") is False, "毎朝1回の予測。常に動くエンドポイントは要らない"
    jan = x["evaluation"]["january"]
    assert jan["model"] < jan["baseline"], "作ったあとの期間で、ベースラインに勝っているか確かめよう"
    text = " ".join(map(str, d.get("conditions") or []))
    assert "予報" in text, "1月の確かめでは天気に実際の値を使った。予報で確かめることも条件に"
