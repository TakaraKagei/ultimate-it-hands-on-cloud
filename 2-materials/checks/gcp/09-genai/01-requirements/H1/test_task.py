"""CG01-GENAI-001-H1 のチェック内容（社内規程Q&Aの設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def text(x):
    return " ".join(map(str, x)) if isinstance(x, (list, tuple)) else str(x or "")


def test_1_答え方の約束():
    p = d().get("problem", {})
    assert p.get("must_cite") is True, "problem.must_cite：根拠の規程と条を、必ず示す？"
    assert "総務" in text(p.get("unknown_answer")), "problem.unknown_answer：書いていないことを聞かれたら、どこへ案内する？"


def test_2_入れるデータの線引き():
    x = d().get("data", {})
    ex = x.get("exclude") or {}
    assert "private" in ex and "archive" in ex, "data.exclude：private と archive を、検索の対象から外す理由を書こう"
    assert x.get("update"), "data.update：規程が変わったら、どうする？"


def test_3_分け方と検索():
    x = d()
    c = x.get("chunking", {})
    assert c.get("unit") == "article", "chunking.unit：条ごとに分けよう"
    assert {"title", "article"} <= set(c.get("keep") or []), "chunking.keep：どのかたまりにも、規程の名前と条を入れる"
    assert c.get("why_not_fixed"), "chunking.why_not_fixed：決まった文字数で切ると、何が困る？"
    r = x.get("retrieval", {})
    assert r.get("method") == "vector", "retrieval.method"
    assert isinstance(r.get("top_k"), int) and 1 <= r["top_k"] <= 10, "retrieval.top_k"
    b = r.get("baseline") or {}
    assert b.get("hit_at_3") == 75.0, "retrieval.baseline.hit_at_3 には、chunk.py で測った値を入れよう"


def test_4_答えない話題():
    x = d()
    assert len(x.get("answer_rules") or []) >= 3, "answer_rules：答え方の決まりを3つ以上"
    rf = x.get("refuse") or {}
    topics = text(rf.get("topics"))
    assert "給与" in topics or "個人情報" in topics, "refuse.topics：ほかの職員の個人情報・給与"
    assert "税" in topics, "refuse.topics：顧客の税金の個別の相談"
    assert rf.get("prompt_injection"), "refuse.prompt_injection：指示を上書きしようとする質問への対応"


def test_5_評価と記録と費用():
    x = d()
    e = x.get("evaluation", {})
    m = text(e.get("metrics"))
    for k in ("answer", "source", "unknown", "refuse"):
        assert k in m, f"evaluation.metrics に {k} を入れよう（eval.yml の種類を見よう）"
    assert e.get("pass"), "evaluation.pass：合格の線"
    lg = x.get("logging", {})
    assert isinstance(lg.get("retention_days"), int) and lg.get("access"), "logging：残す期間と、見られる人"
    c = x.get("cost", {})
    assert isinstance(c.get("month_usd"), (int, float)) and c.get("within_budget") is True, "cost.month_usd と within_budget"
    g = x.get("generation", {})
    assert g.get("model") and g.get("region"), "generation.model と region（データをどこで処理するか）"
