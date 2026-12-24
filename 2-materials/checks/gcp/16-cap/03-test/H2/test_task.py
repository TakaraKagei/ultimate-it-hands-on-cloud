"""CG01-CAP-003-H2 のチェック内容（運用の手順書と、試験の結果）。"""

from helpers import load_yaml


def rb():
    return load_yaml("runbook.yml")


def test_1_アラームごとの手順():
    alarms = rb()["alarms"]
    assert len(alarms) >= 4, "アラートのポリシー（5xx・遅さ・外からの確認）と混雑ごとに書こう"
    for a in alarms:
        assert a.get("means") and a.get("first_check") and a.get("actions"), f"{a.get('name')}：意味・まず見ること・すること"
        assert a.get("escalate_after_min"), f"{a.get('name')}：何分で次の人に上げるか"


def test_2_負荷試験の結果():
    lt = rb()["load_test"]
    assert lt["rush"]["accepted"] == 40 and lt["rush"]["errors"] == 0, "rush：ちょうど40件が通り、誤りなし"
    assert lt["peak"]["rps"] >= 20 and lt["peak"]["p95_ms"] <= 1000, "peak：毎秒20件で p95 が1秒以内"
    assert lt.get("first_try") and lt.get("fixes"), "最初の試験で分かったことと、直したことも残す"


def test_3_障害の試験():
    ft = rb()["failure_tests"]
    assert ft, "障害の試験を1つ以上"
    broke = [f for f in ft if f.get("detected_after_s")]
    assert broke and broke[0].get("recovered_after_s") is not None, "壊してから気づくまで・戻すまでの秒"
    assert any(f.get("restore_minutes") for f in ft), "データを戻す試験（PITR）も"


def test_4_稼働の前にすること():
    d = rb()
    pre = " ".join(d["pre_launch"])
    assert "同時実行" in pre, "台数と同時実行の上限で足りるかを、稼働の前に確かめる"
    assert "メール" in pre or "通知" in pre, "アラームの知らせ先を登録する"
    assert d["procedures"].get("restore") and d["procedures"].get("cost_check"), "戻し方と、費用の確かめ方"
