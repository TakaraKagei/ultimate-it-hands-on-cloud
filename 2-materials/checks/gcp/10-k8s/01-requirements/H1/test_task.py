"""CG01-K8S-001-H1 のチェック内容（シフトくんの設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_なぜKubernetesか():
    p = d().get("platform") or {}
    assert p.get("choice") == "gke_autopilot", "ノードの面倒を見られないチームに合う、GKE の動かし方は？"
    assert len(p.get("why") or []) >= 2, "選んだ理由を2つ以上"
    assert "cloud_run" in (p.get("alternatives") or {}), "Cloud Run と比べよう"


def test_2_テナントの分け方():
    t = d().get("tenancy") or {}
    assert t.get("model") == "namespace_per_tenant", "テナントごとに名前空間を分けよう"
    alt = t.get("alternatives") or {}
    assert {"cluster_per_tenant", "shared_app"} <= set(alt), "クラスタを分ける案と、1つのアプリで分け合う案と比べよう"


def test_3_重ねて分ける():
    i = d().get("isolation") or {}
    for k in ("data", "network", "resources", "kubernetes_api"):
        assert i.get(k), f"isolation.{k}：何で分けるか"
    assert "Workload Identity" in i["data"], "データは、テナントごとの権限（Workload Identity）で分けよう"
    assert "NetworkPolicy" in i["network"], "通信は NetworkPolicy で分けよう"


def test_4_台数と入れ替えと費用():
    s = d().get("scaling") or {}
    assert s.get("max_replicas") == {"standard": 2, "premium": 4}, "プランの約束（standard 2台・premium 4台）"
    dep = d().get("deploy") or {}
    assert dep.get("max_unavailable") == 0, "止めずに入れ替えるには、maxUnavailable は？"
    c = d().get("cost") or {}
    assert isinstance(c.get("month_usd"), (int, float)) and c["month_usd"] < 140, "月2万円（約$130）に収まる見積もり"
