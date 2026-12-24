"""CA01-K8S-001-H2 のチェック内容（テナントごとのマニフェストを作る）。"""

from helpers import load

T = {"id": "himawari", "plan": "standard"}
PLAN = {"max_replicas": 2, "cpu_quota": "1", "memory_quota": "1Gi"}


def docs():
    return load("render").render(T, PLAN, "img:v1", "abc123")


def kind(k):
    return [x for x in docs() if x["kind"] == k]


def test_1_名前空間と上限():
    ns = kind("Namespace")[0]
    assert ns["metadata"]["name"] == "tenant-himawari", "名前空間の名前は tenant-<id>"
    assert ns["metadata"]["labels"].get("shift.example/tenant") == "himawari", "テナントのラベルを付けよう"
    q = kind("ResourceQuota")[0]["spec"]["hard"]
    assert q.get("requests.cpu") == "1" and q.get("requests.memory") == "1Gi", "プランの上限を ResourceQuota に"
    assert kind("LimitRange"), "requests を書き忘れたときの既定の値（LimitRange）"
    assert all(x["metadata"].get("namespace") == "tenant-himawari" for x in docs() if x["kind"] != "Namespace"), \
        "名前空間の中のものには、namespace を付けよう"


def test_2_通信は既定で拒否():
    nps = kind("NetworkPolicy")
    deny = [n for n in nps if n["spec"]["podSelector"] == {} and "ingress" not in n["spec"]]
    assert deny and deny[0]["spec"]["policyTypes"] == ["Ingress"], "入ってくる通信を、すべて拒否する NetworkPolicy"
    allow = [n for n in nps if n["spec"].get("ingress")]
    assert allow, "許す通信の NetworkPolicy"
    froms = [f for r in allow[0]["spec"]["ingress"] for f in r["from"]]
    assert {"podSelector": {}} in froms, "同じ名前空間の Pod からは許そう"
    cidrs = {f["ipBlock"]["cidr"] for f in froms if "ipBlock" in f}
    assert {"10.40.0.0/24", "10.40.1.0/24"} <= cidrs, "ALB を置く公開のサブネットの範囲を許そう"
    assert "10.40.0.0/16" not in cidrs, "VPC 全体を許すと、ほかのテナントの Pod まで許してしまう"
    assert not any("namespaceSelector" in f for f in froms), "ほかの名前空間からは許さない"


def test_3_Podの設定():
    pod = kind("Deployment")[0]["spec"]["template"]["spec"]
    c = pod["containers"][0]
    assert pod.get("serviceAccountName") == "api", "テナントのサービスアカウント（api）で動かそう"
    assert pod.get("automountServiceAccountToken") is False, "Kubernetes の API のトークンは渡さない"
    assert c["resources"]["requests"].get("cpu") and c["resources"]["requests"].get("memory"), "requests を書こう"
    assert c["resources"]["limits"].get("memory"), "メモリの limits を書こう"
    sc = c.get("securityContext") or {}
    assert sc.get("allowPrivilegeEscalation") is False and sc.get("readOnlyRootFilesystem") is True, "コンテナを固く"
    assert sc.get("capabilities", {}).get("drop") == ["ALL"], "capabilities をすべて外そう"
    assert pod.get("securityContext", {}).get("runAsNonRoot") is True, "root で動かさない"
    assert c["readinessProbe"]["httpGet"]["path"] == "/readyz", "準備できたかは /readyz で見よう"
    env = {e["name"]: e["value"] for e in c["env"]}
    assert env.get("TENANT") == "himawari" and env.get("BUCKET") == "uitho-shift-himawari-abc123", "TENANT と BUCKET"


def test_4_入れ替えと台数():
    dep = kind("Deployment")[0]["spec"]["strategy"]["rollingUpdate"]
    assert dep.get("maxUnavailable") == 0, "止めずに入れ替える：maxUnavailable は 0"
    h = kind("HorizontalPodAutoscaler")[0]["spec"]
    assert h["maxReplicas"] == 2 and h["minReplicas"] == 1, "プランの最大台数を HPA に"
    assert h["metrics"][0]["resource"]["target"]["averageUtilization"] == 60, "CPU 60% を目安に増やそう"
    assert kind("Service")[0]["spec"]["ports"][0]["targetPort"] == 8080, "Service は Pod の 8080 に送ろう"
