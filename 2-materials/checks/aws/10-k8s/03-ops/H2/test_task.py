"""CA01-K8S-003-H2 のチェック内容（運用の試験の結果）。"""

from helpers import load_yaml


def r():
    return load_yaml("results.yml")


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_台数が増えた():
    a = r().get("autoscaling") or {}
    k, h = a.get("kamome") or {}, a.get("himawari") or {}
    assert max(k.get("replicas") or [0]) == 4 and max(h.get("replicas") or [0]) == 2, "プランの最大台数まで増えた？"
    assert k.get("errors") == 0 and h.get("errors") == 0, "失敗の数"
    assert num(a.get("scale_down_seconds")) and a["scale_down_seconds"] >= 300, "負荷が止まってから戻るまで（すぐには下げない）"


def test_2_止めずに入れ替えた():
    u = r().get("rolling_update") or {}
    assert u.get("errors") == 0 and num(u.get("requests")) and u["requests"] > 0, "負荷をかけたまま入れ替えて、失敗は？"
    b = r().get("bad_rollout") or {}
    assert b.get("new_pod") and num(b.get("old_pods_serving")) and b["old_pods_serving"] > 0, "壊れた版に入れ替えたとき"
    assert "undo" in str(b.get("rollback")), "どう戻したか"


def test_3_上限():
    q = r().get("quota") or {}
    assert q.get("extra_deployment") == "rejected" and "exceeded quota" in str(q.get("message")), "上限を超えたときの様子"
    assert num(q.get("created_pods")) and q["created_pods"] < 4, "4台のうち、何台まで作られた？"


def test_4_気づいたこと():
    assert len(r().get("observations") or []) >= 2, "運用で気づいたこと（2つ以上）"
