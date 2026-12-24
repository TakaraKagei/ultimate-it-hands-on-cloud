"""CA01-CAP-004-H1 のチェック内容（納品の点検と引き継ぎ）。"""

from helpers import load_yaml


def d():
    return load_yaml("delivery.yml")


def test_1_納めるもの():
    rfp = {x["rfp"] for x in d()["deliverables"]}
    assert rfp >= {1, 2, 3, 4, 5}, "RFP の5つの納めるものを、全部ファイルに結びつけよう"
    assert all(x.get("files") for x in d()["deliverables"]), "それぞれ、どのファイルか"


def test_2_要件ごとの証拠():
    acc = d()["acceptance"]
    assert len(acc) >= 7, "RFP の守ってほしいこと・作ってほしいものを、1つずつ確かめる"
    assert all(a.get("evidence") for a in acc), "何で確かめたか（証拠）を書こう"
    text = " ".join(a["req"] for a in acc)
    for w in ("40", "1秒", "1年", "5,000"):
        assert w in text, f"「{w}」の要件の確かめも入れよう"


def test_3_正直に書く():
    x = d()
    not_ok = [a for a in x["acceptance"] if a.get("ok") is False]
    assert not_ok, "まだ確かめられないもの（稼働後に測る可用性など）は ok: false"
    assert x["open_items"], "残っていることを、隠さずに書く"


def test_4_引き継ぎと片付け():
    x = d()
    never = " ".join(x["handover"]["never_give"])
    assert "アクセスキー" in never or "パスワード" in never, "個人の鍵やパスワードは渡さない"
    order = " ".join(x["cleanup"]["order"])
    assert "destroy" in order and "leftovers" in order, "消したあと、残っていないことをプログラムで確かめる"
