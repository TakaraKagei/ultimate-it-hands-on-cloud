"""CG01-COST-001-H2 のチェック内容（請求の明細を、ラベルで分けて配る）。"""

from helpers import WORKSPACE, load

DATA = WORKSPACE / "gcp" / "15-cost" / "data" / "billing_2027-10.csv"


def mod():
    return load("cost_report")


def row(cost, resource="r", **labels):
    return {"service": "Compute Engine", "resource": resource, "sku": "s", "cost": cost, "labels": labels}


def test_1_明細を読む():
    rows = mod().load(DATA)
    assert len(rows) == 27, f"10月の明細は27行（{len(rows)}行）"
    assert rows[0]["labels"] == {"team": "app", "env": "prod", "owner": "sato"}, "ラベルの key/value のリストを辞書に"
    gpu = next(r for r in rows if r["resource"] == "ml-train-1")
    assert gpu["cost"] == 587.5, "費用は cost に credits（負の値）を足したもの"


def test_2_ラベルごとの合計():
    m = mod()
    rows = [row(10.0, team="app"), row(5.554, team="app"), row(3.0), row(2.0, teamname="ml")]
    assert m.by_label(rows, "team") == {"app": 15.55, "(ラベルなし)": 5.0}, "ラベルがなければ (ラベルなし)。小数2桁"
    norm = [dict(r, labels=m.normalize(r["labels"], {"teamname": "team"})) for r in rows]
    assert m.by_label(norm, "team")["ml"] == 2.0, "normalize で表記ゆれをそろえる"


def test_3_そろっていないリソース():
    m = mod()
    rows = [row(1, "a", team="app", env="prod", owner="x"), row(1, "b", team="app"), row(1, "b", team="app"), row(1, "")]
    assert m.missing_labels(rows) == ["b"], "名前のあるリソースだけ、重ならないように"


def test_4_共通の費用を配る():
    m = mod()
    out = m.allocate({"app": 300.0, "ml": 100.0, "shared": 40.0, "(ラベルなし)": 60.0})
    assert out == {"app": 375.0, "ml": 125.0}, "shared とラベルなしを、直接の費用の割合で配る"
    rows = m.load(DATA)
    for r in rows:
        r["labels"] = m.normalize(r["labels"], {"teamname": "team", "チーム": "team"})
    totals = m.by_label(rows, "team")
    assert totals["ml"] == 880.78 and totals["(ラベルなし)"] == 288.44, f"10月のチームごとの合計（{totals}）"
