"""CG01-K8S-002-H1 のチェック内容（GKE Autopilot・Gateway・テナントの権限）。"""

import yaml

from helpers import load, read


def test_1_クラスタとイメージ():
    s = read("setup.sh")
    assert "create-auto" in s, "Autopilot のクラスタ（create-auto）を作ろう"
    assert "asia-northeast1" in s and "project=uitho-cloud" in s, "東京に、ラベル project=uitho-cloud を付けて"
    assert "gcloud builds submit" in s, "手元の docker の設定を変えずに、Cloud Build でイメージを作ろう"


def test_2_テナントの権限():
    s = read("setup.sh")
    assert "roles/storage.objectViewer" in s, "テナントのバケットは、読む権限だけ"
    assert "principal://iam.googleapis.com/projects/" in s and "subject/ns/tenant-" in s, \
        "Workload Identity Federation：テナントの名前空間の KSA を principal で指定しよう"
    assert "--public-access-prevention" in s and "--uniform-bucket-level-access" in s, "バケットは公開を防ぎ、権限はバケット単位で"


def test_3_入口():
    docs = list(yaml.safe_load_all(read("gateway.yaml")))
    gw = [d for d in docs if d and d["kind"] == "Gateway"][0]
    assert gw["metadata"]["namespace"] != "default" and not gw["metadata"]["namespace"].startswith("tenant-"), \
        "Gateway は、テナントではない運営の名前空間に置こう"
    sel = gw["spec"]["listeners"][0]["allowedRoutes"]["namespaces"]
    assert sel.get("from") == "Selector", "HTTPRoute を付けられる名前空間を、ラベルで限ろう"
    r = load("routes").route("kamome")
    route = [x for x in r if x["kind"] == "HTTPRoute"][0]
    assert route["metadata"]["namespace"] == "tenant-kamome", "HTTPRoute はテナントの名前空間に置く"
    assert route["spec"]["hostnames"] == ["kamome.shift.example"], "テナントごとのホスト名で振り分けよう"
    hc = [x for x in r if x["kind"] == "HealthCheckPolicy"]
    assert hc and hc[0]["spec"]["default"]["config"]["httpHealthCheck"]["requestPath"] == "/readyz", \
        "ロードバランサのヘルスチェックに /readyz を見させよう"


def test_4_片付け():
    t = read("teardown.sh")
    assert t.find("gateway.yaml") < t.find("clusters delete"), "クラスタより先に Gateway を消そう（ロードバランサが残らないように）"
    assert "storage rm" in t and "repositories delete" in t, "バケットとリポジトリも消そう"
