"""CA01-K8S-002-H1 のチェック内容（EKS Auto Mode・Pod Identity・ALB）。"""

import re

import yaml

from helpers import load, read


def test_1_クラスタ():
    e = read("infra/eks.tf")
    assert re.search(r"compute_config\s*{\s*enabled\s*=\s*true", e), "EKS Auto Mode（compute_config を有効に）でノードを任せよう"
    assert "elastic_load_balancing" in e, "ロードバランサの管理も Auto Mode に任せよう"
    assert '"metrics-server"' in e, "HPA が CPU を読めるように、metrics-server のアドオンを足そう"
    n = read("infra/network.tf")
    assert '"kubernetes.io/role/elb"' in n, "ALB を置く公開のサブネットに、目印のタグを付けよう"
    assert "aws_nat_gateway" in n, "非公開のサブネットのノードが、イメージを取れるように"


def test_2_テナントの権限():
    m = read("infra/modules/tenant/main.tf")
    assert "aws_eks_pod_identity_association" in m, "EKS Pod Identity で、テナントのサービスアカウントにロールを結び付けよう"
    assert "pods.eks.amazonaws.com" in m, "ロールを使えるのは、Pod Identity（pods.eks.amazonaws.com）だけ"
    assert '"s3:GetObject"' in m and "${aws_s3_bucket.this.arn}/*" in m, "そのテナントのバケットを読む権限だけ"
    assert "aws_s3_bucket_public_access_block" in m, "バケットの公開を防ごう"
    assert re.search(r'namespace\s*=\s*"tenant-\$\{var\.id\}"', m), "結び付けるのは、tenant-<id> の名前空間"
    t = read("infra/tenants.tf")
    assert "for_each" in t and "tenants.yml" in t, "テナントの一覧から、テナントの数だけ作ろう"


def test_3_入口():
    docs = [d for d in yaml.safe_load_all(read("ingress-class.yaml")) if d]
    p = [d for d in docs if d["kind"] == "IngressClassParams"][0]["spec"]
    assert p.get("scheme") == "internet-facing" and p.get("group", {}).get("name"), "インターネット向けの ALB を、group で1つにまとめよう"
    assert "tags" not in p, "tags は書かない（Auto Mode の管理ポリシーは、決まったタグしか付けられない）"
    assert any(d["kind"] == "ConfigMap" and d["data"].get("enable-network-policy-controller") == "true" for d in docs), \
        "Auto Mode では、NetworkPolicy を効かせる ConfigMap が要る"
    ing = load("ingress").ingress("kamome")
    assert ing["metadata"]["namespace"] == "tenant-kamome", "Ingress はテナントの名前空間に置く"
    assert ing["spec"]["rules"][0]["host"] == "kamome.shift.example", "テナントごとのホスト名で振り分けよう"
    assert ing["metadata"]["annotations"].get("alb.ingress.kubernetes.io/healthcheck-path") == "/readyz", \
        "ALB のヘルスチェックに /readyz を見させよう"


def test_4_片付け():
    t = read("teardown.sh")
    assert t.find("delete ingress") < t.find("destroy"), "Terraform で消す前に、Ingress を消そう（ALB が残らないように）"
    s = read("setup.sh")
    assert "render.py" in s and "ingress.py" in s, "01 の render.py でテナントを作り、Ingress を足そう"
