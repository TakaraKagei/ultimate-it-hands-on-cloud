"""CA01-NET-001-H1 のチェック内容（アドレスの計画・つなぎ方・名前・費用を1つの設計にする）。"""

import ipaddress

from helpers import load_yaml


def plan():
    return load_yaml("network.yml")


def nets(p):
    out = [(s["name"], s["cidr"]) for s in p["sites"]]
    out += [(v["name"], v["cidr"]) for v in p["cloud"]["vpcs"]]
    out += [(r["name"], r["cidr"]) for r in p["cloud"].get("reserved_for_future", [])]
    return [(n, ipaddress.ip_network(c)) for n, c in out]


def test_1_アドレスが重ならない():
    p = plan()
    ns = nets(p)
    for i, (a, x) in enumerate(ns):
        for b, y in ns[i + 1:]:
            assert not x.overlaps(y), f"{a} と {b} が重なっている"
    sup = ipaddress.ip_network(p["cloud"]["supernet"])
    assert not any(sup.overlaps(ipaddress.ip_network(s["cidr"])) for s in p["sites"]), "クラウドの範囲を、社内と重ならないところに"
    assert not sup.overlaps(ipaddress.ip_network("172.31.0.0/16")), "試しに作った VPC（172.31.0.0/16）とも重ならないように"
    assert len(p["cloud"].get("reserved_for_future", [])) >= 2, "将来の環境や拠点の分も、先に取っておこう"


def test_2_本番は2つのAZ():
    prod = next(v for v in plan()["cloud"]["vpcs"] if v["name"] == "prod")
    assert len({s["az"] for s in prod["subnets"]}) >= 2, "本番のサブネットは、2つ以上のアベイラビリティゾーンに"


def test_3_つなぎ方():
    c = plan()["connectivity"]
    f = c["factory_to_cloud"]
    assert len(f["options"]) >= 3, "つなぎ方を3つ以上比べよう"
    chosen = next(o for o in f["options"] if o["name"] == f["choice"])
    assert chosen["internet"] is False, "工場のデータは、インターネットを通さない約束"
    assert f.get("reason") and f.get("backup"), "選んだ理由と、止まったときのことを書こう"
    assert c["dev_to_prod"] is False, "開発から本番へは、つながない"
    psa = plan()["private_service_access"]
    assert psa["nat_gateway"] is False and "s3" in psa["gateway_endpoints"], "出口を作らず、S3 はゲートウェイ型のエンドポイントで"


def test_4_名前と費用():
    p = plan()
    assert p["dns"]["private_zone"].endswith(".internal"), "社内だけの名前（.internal など）"
    total = sum(p["cost_yen_per_month"].values())
    assert total <= p["budget_yen_per_month"], f"費用の合計 {total} 円が、予算 {p['budget_yen_per_month']} 円を超えている"
    assert len(p["not_doing"]) >= 2, "予算のために、しないことと理由を書こう"
