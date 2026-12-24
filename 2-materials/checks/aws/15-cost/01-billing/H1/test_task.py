"""CA01-COST-001-H1 のチェック内容（タグの決まりと、費用の見せ方を設計する）。"""

import csv
import json
import re

from helpers import WORKSPACE, load_yaml


def plan():
    return load_yaml("tagging.yml")


def data_keys():
    with open(WORKSPACE / "aws" / "15-cost" / "data" / "cur_2027-10.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    tags = {k.removeprefix("user_") for r in rows for k in json.loads(r["resource_tags"] or "{}")}
    return tags


def test_1_付けるタグ():
    req = {t["key"]: t for t in plan()["required_tags"]}
    assert {"team", "env", "owner"} <= set(req), "team・env・owner の3つを決めよう"
    for k in req:
        assert re.fullmatch(r"[a-z_]+", k), f"キー {k} は小文字の英字だけに"
    assert set(req["team"]["values"]) >= {"app", "ml", "data", "shared"}, "チームの値を決めよう（共通の shared も）"
    assert all(t.get("why") for t in req.values()), "それぞれ、なぜ付けるかを書こう"


def test_2_表記ゆれ():
    p = plan()
    keys = {t["key"] for t in p["required_tags"]}
    odd = data_keys() - keys
    missing = odd - set(p["aliases"])
    assert not missing, f"明細にある表記ゆれ {sorted(missing)} を、aliases で読み替えよう"


def test_3_付け忘れを防ぐ():
    p = plan()
    hows = " ".join(e["how"] for e in p["enforcement"])
    assert len(p["enforcement"]) >= 3, "付け忘れを防ぐ仕組みを3つ以上"
    assert "default_tags" in hows, "作るときに、Terraform の default_tags で付ける"
    assert p["cost_allocation"]["shared_rule"] == "proportional", "共通の費用は、使った割合で配る"
    assert p["cost_allocation"]["untagged_target_percent"] <= 5, "タグのない費用の目標は5%以下"


def test_4_書き出しと予算():
    p = plan()
    assert any(w in p["export"]["how"] for w in ("CUR", "Athena")), "明細を書き出して、SQL で集計する"
    assert p["budgets"] and all(b.get("forecast") for b in p["budgets"]), "予算は、見込み（forecast）でも知らせる"
    total = next(b for b in p["budgets"] if b["name"] == "total")
    assert total["yen_per_month"] <= 340000 * 0.8 + 1, "来期は2割減らす目標。全体の予算は、10月の8割以下に"
