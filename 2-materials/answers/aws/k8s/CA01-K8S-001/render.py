"""テナントごとの Kubernetes マニフェストを作る（CA01-K8S-001）。

使い方：python render.py ../data/tenants.yml IMAGE SUFFIX [出力フォルダ]
  SUFFIX：バケットの名前に付けた6文字（Terraform の suffix と同じ）
テナント1つにつき、名前空間と、その中のもの一式を 1 つの YAML ファイルに書き出す。
"""

import sys
from pathlib import Path

import yaml

PORT = 8080
# ALB は公開のサブネットに置かれ、Pod に直接送る（ip ターゲット）。その送信元の範囲。
# VPC 全体（10.40.0.0/16）を許すと、Pod も VPC の IP を使うので、ほかのテナントの Pod まで許してしまう
LB_RANGES = ["10.40.0.0/24", "10.40.1.0/24"]


def namespace(t):
    return {"apiVersion": "v1", "kind": "Namespace",
            "metadata": {"name": f"tenant-{t['id']}",
                         "labels": {"shift.example/tenant": t["id"], "shift.example/plan": t["plan"]}}}


def quota(t, plan):
    return {"apiVersion": "v1", "kind": "ResourceQuota",
            "metadata": {"name": "tenant-quota", "namespace": f"tenant-{t['id']}"},
            "spec": {"hard": {"requests.cpu": plan["cpu_quota"], "requests.memory": plan["memory_quota"],
                              "limits.memory": plan["memory_quota"], "pods": str(plan["max_replicas"] + 2)}}}


def limits(t):
    """requests を書き忘れたコンテナにも、既定の値を付ける。"""
    return {"apiVersion": "v1", "kind": "LimitRange",
            "metadata": {"name": "defaults", "namespace": f"tenant-{t['id']}"},
            "spec": {"limits": [{"type": "Container",
                                 "defaultRequest": {"cpu": "250m", "memory": "256Mi"},
                                 "default": {"memory": "256Mi"}}]}}


def network_policies(t):
    """入ってくる通信は、同じ名前空間の中と、ロードバランサからだけ許す。"""
    ns = f"tenant-{t['id']}"
    deny = {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy",
            "metadata": {"name": "default-deny-ingress", "namespace": ns},
            "spec": {"podSelector": {}, "policyTypes": ["Ingress"]}}
    allow = {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy",
             "metadata": {"name": "allow-same-namespace-and-lb", "namespace": ns},
             "spec": {"podSelector": {"matchLabels": {"app": "api"}}, "policyTypes": ["Ingress"],
                      "ingress": [
                          {"from": [{"podSelector": {}}]},
                          {"from": [{"ipBlock": {"cidr": c}} for c in LB_RANGES],
                           "ports": [{"protocol": "TCP", "port": PORT}]}]}}
    return [deny, allow]


def service_account(t):
    return {"apiVersion": "v1", "kind": "ServiceAccount",
            "metadata": {"name": "api", "namespace": f"tenant-{t['id']}"}}


def deployment(t, image, suffix):
    ns = f"tenant-{t['id']}"
    probe = lambda path, period: {"httpGet": {"path": path, "port": PORT}, "periodSeconds": period}
    return {"apiVersion": "apps/v1", "kind": "Deployment",
            "metadata": {"name": "api", "namespace": ns, "labels": {"app": "api"}},
            "spec": {
                "replicas": 1,
                "selector": {"matchLabels": {"app": "api"}},
                "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
                "template": {
                    "metadata": {"labels": {"app": "api", "shift.example/tenant": t["id"]}},
                    "spec": {
                        "serviceAccountName": "api",
                        "automountServiceAccountToken": False,   # Kubernetes の API は使わない（Pod Identity には要らない）
                        "securityContext": {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}},
                        "containers": [{
                            "name": "api", "image": image,
                            "ports": [{"containerPort": PORT}],
                            "env": [{"name": "TENANT", "value": t["id"]},
                                    {"name": "BUCKET", "value": f"uitho-shift-{t['id']}-{suffix}"},
                                    {"name": "AWS_REGION", "value": "ap-northeast-1"}],
                            "resources": {"requests": {"cpu": "250m", "memory": "256Mi"},
                                          "limits": {"memory": "256Mi"}},
                            "readinessProbe": probe("/readyz", 10),
                            "livenessProbe": probe("/healthz", 20),
                            "securityContext": {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
                                                "capabilities": {"drop": ["ALL"]}},
                        }],
                    },
                },
            }}


def service(t):
    return {"apiVersion": "v1", "kind": "Service",
            "metadata": {"name": "api", "namespace": f"tenant-{t['id']}"},
            "spec": {"selector": {"app": "api"}, "ports": [{"port": 80, "targetPort": PORT}]}}


def hpa(t, plan):
    return {"apiVersion": "autoscaling/v2", "kind": "HorizontalPodAutoscaler",
            "metadata": {"name": "api", "namespace": f"tenant-{t['id']}"},
            "spec": {"scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": "api"},
                     "minReplicas": 1, "maxReplicas": plan["max_replicas"],
                     "metrics": [{"type": "Resource",
                                  "resource": {"name": "cpu", "target": {"type": "Utilization", "averageUtilization": 60}}}]}}


def render(t, plan, image, suffix):
    return [namespace(t), quota(t, plan), limits(t), *network_policies(t), service_account(t),
            deployment(t, image, suffix), service(t), hpa(t, plan)]


def main(argv=None):
    argv = argv or sys.argv[1:]
    data = yaml.safe_load(Path(argv[0]).read_text(encoding="utf-8"))
    out = Path(argv[3] if len(argv) > 3 else "out")
    out.mkdir(exist_ok=True)
    for t in data["tenants"]:
        docs = render(t, data["plans"][t["plan"]], argv[1], argv[2])
        (out / f"{t['id']}.yaml").write_text(yaml.safe_dump_all(docs, allow_unicode=True, sort_keys=False), encoding="utf-8")
        print(f"{out / (t['id'] + '.yaml')}：{len(docs)}個")


if __name__ == "__main__":
    main()
