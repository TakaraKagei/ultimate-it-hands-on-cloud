"""CA01-ML-002-H2 のチェック内容（結果と承認の判断）。"""

from helpers import load_yaml


def r():
    return load_yaml("results.yml")


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_上限を記録した():
    q = r().get("quotas") or {}
    for k in ("training_ml_m5_large", "transform_ml_m5_large", "processing_ml_t3_medium"):
        assert num(q.get(k)), f"quotas.{k}（自分のアカウントで調べた台数）"
    d = r().get("design_change") or {}
    assert d.get("from") and d.get("to") and d.get("reason"), "01の設計から何を、なぜ変えたか"


def test_2_時間と評価():
    x = r()
    runs = x.get("runs") or {}
    assert num(runs.get("train_sec")) and num(runs.get("predict_sec")), "ジョブにかかった秒数を測ろう"
    ev = x.get("evaluation") or {}
    for period in ("december", "january"):
        v = ev.get(period) or {}
        assert num(v.get("model")) and num(v.get("baseline")), f"evaluation.{period} の model と baseline（WAPE）"
        assert 5 < v["model"] < 60 and 5 < v["baseline"] < 60, "WAPE は % で書こう（0.15 ではなく 15）"


def test_3_つまずきを残した():
    t = r().get("troubles") or []
    assert t and all(i.get("symptom") and i.get("cause") and i.get("fix") for i in t), \
        "つまずいたことを、symptom・cause・fix で1つ以上"


def test_4_承認の判断():
    x = r()
    a = x.get("approval") or {}
    jan = x["evaluation"]["january"]
    assert isinstance(a.get("approve"), bool) and a.get("reason"), "approve（true/false）と理由"
    if jan["model"] >= jan["baseline"]:
        assert a["approve"] is False, "作ったあとの期間でベースラインに勝てないなら、承認しない"
    assert len(a.get("conditions") or []) >= 1, "本番で使う前に、まだ確かめることを書こう"
    text = " ".join(map(str, a.get("conditions") or []))
    assert "予報" in text or "forecast" in text, "1月の確かめでは天気に実際の値を使った。予報で確かめることも条件に"
