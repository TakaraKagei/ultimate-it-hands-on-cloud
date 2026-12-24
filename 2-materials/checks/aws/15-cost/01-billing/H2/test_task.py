"""CA01-COST-001-H2 のチェック内容（請求の明細を、タグで分けて配る）。"""

from helpers import WORKSPACE, load

DATA = WORKSPACE / "aws" / "15-cost" / "data" / "cur_2027-10.csv"


def mod():
    return load("cost_report")


def row(cost, resource="r", **tags):
    return {"service": "AmazonEC2", "resource": resource, "usage": "u", "cost": cost, "tags": tags}


def test_1_明細を読む():
    rows = mod().load(DATA)
    assert len(rows) == 27, f"10月の明細は27行（{len(rows)}行）"
    first = rows[0]
    assert first["tags"] == {"team": "app", "env": "prod", "owner": "sato"}, "タグのキーの頭の user_ を外す"
    assert abs(sum(r["cost"] for r in rows) - 2272.66) < 0.01, "費用は数値にする"


def test_2_タグごとの合計():
    m = mod()
    rows = [row(10.0, team="app"), row(5.554, team="app"), row(3.0), row(2.0, Team="ml")]
    assert m.by_tag(rows, "team") == {"app": 15.55, "(タグなし)": 5.0}, "タグがなければ (タグなし)。小数2桁"
    norm = [dict(r, tags=m.normalize(r["tags"], {"Team": "team"})) for r in rows]
    assert m.by_tag(norm, "team")["ml"] == 2.0, "normalize で表記ゆれをそろえる"


def test_3_そろっていないリソース():
    m = mod()
    rows = [row(1, "a", team="app", env="prod", owner="x"), row(1, "b", team="app"), row(1, "b", team="app"), row(1, "")]
    assert m.missing_tags(rows) == ["b"], "名前のあるリソースだけ、重ならないように"


def test_4_共通の費用を配る():
    m = mod()
    out = m.allocate({"app": 300.0, "ml": 100.0, "shared": 40.0, "(タグなし)": 60.0})
    assert out == {"app": 375.0, "ml": 125.0}, "shared とタグなしを、直接の費用の割合で配る"
    rows = m.load(DATA)
    for r in rows:
        r["tags"] = m.normalize(r["tags"], {"Team": "team", "チーム": "team"})
    totals = m.by_tag(rows, "team")
    assert totals["ml"] == 1064.38 and totals["(タグなし)"] == 288.44, f"10月のチームごとの合計（{totals}）"
