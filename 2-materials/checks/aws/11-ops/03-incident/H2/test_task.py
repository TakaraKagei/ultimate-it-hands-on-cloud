"""CA01-OPS-003-H2 のチェック内容（障害対応の演習：ランブック・結果・ポストモーテム）。"""

import re

from helpers import load_yaml, read


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_ランブック():
    r = read("runbook.md")
    for word, why in (("影響", "まず影響を確かめる"), ("戻す", "迷ったら戻す手順"), ("連絡", "だれに、いつ連絡するか"), ("ポストモーテム", "終わったあとにすること")):
        assert word in r, f"ランブックに「{word}」がない：{why}"
    assert "```" in r, "そのまま使えるコマンドやクエリを書いておこう"
    assert len(re.findall(r"(?m)^- \[ \]", r)) >= 5, "チェックボックス（- [ ]）で、手順を1つずつ確かめられるようにしよう"


def test_2_演習の結果():
    d = load_yaml("results.yml").get("drill") or {}
    for k in ("page_seconds", "detect_to_rollback_seconds", "recover_seconds", "bad_requests"):
        assert num(d.get(k)), f"drill.{k}：演習で測った値"
    assert d.get("cause", {}).get("release") and d["cause"].get("error"), "drill.cause：絞り込んだ版とエラー"
    assert num(d.get("budget_used_percent")), "drill.budget_used_percent：使った予算（28日分の何%か）"
    assert d["page_seconds"] > 300, "ふだんの通信を1時間以上流してから測ると、長い窓が鳴るまで5分より長くかかる"


def test_3_ポストモーテム():
    p = read("postmortem.md")
    for h in ("要約", "影響", "時系列", "原因", "うまくいったこと", "次にすること"):
        assert re.search(rf"(?m)^## .*{h}", p), f"ポストモーテムに「## {h}」の見出しがない"
    assert re.search(r"\d+:\d\d", p), "時系列に時刻を書こう"
    assert re.search(r"\d+\s*件", p) and "%" in p, "影響を、件数と割合（予算）で書こう"
    assert re.search(r"担当", p) and re.search(r"期限", p), "次にすることには、担当と期限を"
    for w in ("のせい", "ミスした人", "不注意"):
        assert w not in p, "だれかを責める書き方をしない（仕組みを直す）"
