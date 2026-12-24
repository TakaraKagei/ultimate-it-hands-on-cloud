"""テナントごとの Ingress を作る（CA01-K8S-002）。

使い方：python ingress.py ../data/tenants.yml > out/ingress.yaml
"""

import sys
from pathlib import Path

import yaml


def ingress(t):
    return {"apiVersion": "networking.k8s.io/v1", "kind": "Ingress",
            "metadata": {"name": "api", "namespace": f"tenant-{t}",
                         # ALB のヘルスチェックは、既定では / を見る。/readyz を見させる
                         "annotations": {"alb.ingress.kubernetes.io/healthcheck-path": "/readyz"}},
            "spec": {"ingressClassName": "shift",
                     "rules": [{"host": f"{t}.shift.example",
                                "http": {"paths": [{"path": "/", "pathType": "Prefix",
                                                    "backend": {"service": {"name": "api", "port": {"number": 80}}}}]}}]}}


if __name__ == "__main__":
    data = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(yaml.safe_dump_all([ingress(t["id"]) for t in data["tenants"]], allow_unicode=True, sort_keys=False))
