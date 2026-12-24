"""テナントごとの HTTPRoute と HealthCheckPolicy を作る（CG01-K8S-002）。"""
import sys
from pathlib import Path
import yaml


def route(t):
    ns = f"tenant-{t}"
    return [
        {"apiVersion": "gateway.networking.k8s.io/v1", "kind": "HTTPRoute",
         "metadata": {"name": "api", "namespace": ns},
         "spec": {"parentRefs": [{"name": "shift", "namespace": "shift-gateway"}],
                  "hostnames": [f"{t}.shift.example"],
                  "rules": [{"backendRefs": [{"name": "api", "port": 80}]}]}},
        # ロードバランサのヘルスチェックは、既定では / を見る。/readyz を見させる
        {"apiVersion": "networking.gke.io/v1", "kind": "HealthCheckPolicy",
         "metadata": {"name": "api", "namespace": ns},
         "spec": {"default": {"config": {"type": "HTTP", "httpHealthCheck": {"port": 8080, "requestPath": "/readyz"}}},
                  "targetRef": {"group": "", "kind": "Service", "name": "api"}}},
    ]


if __name__ == "__main__":
    data = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
    docs = [d for t in data["tenants"] for d in route(t["id"])]
    print(yaml.safe_dump_all(docs, allow_unicode=True, sort_keys=False))
