"""CA01-NET-003-H2 のチェック内容（VPN が道を教え合えているかをまとめる）。"""

import json

from helpers import WORKSPACE, load

DATA = WORKSPACE / "aws" / "13-net" / "data" / "vpn"
AWS, GCP = "10.16.0.0/16", "10.21.0.0/22"


def j(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def test_1_AWSの見方():
    s = load("status")
    assert s.aws_tunnels(j("aws_vpn_up.json")) == [{"status": "UP", "routes": 1}, {"status": "UP", "routes": 1}]
    assert s.aws_tunnels(j("aws_vpn_one_down.json"))[0] == {"status": "DOWN", "routes": 0}
    assert s.aws_propagated(j("aws_route_table.json")) == [GCP], "ルート表のうち、伝播で入った宛先（Origin）だけ"


def test_2_GoogleCloudの見方():
    s = load("status")
    peers = s.gcp_peers(j("gcp_router.json"))
    assert [p["state"] for p in peers] == ["Established", "Established"], f"BGP の相手：{peers}"
    assert s.gcp_learned(j("gcp_router.json")) == [AWS], "Cloud Router が BGP で教わった宛先（bestRoutesForRouter）"


def test_3_まとめ():
    s = load("status")
    r = s.report(j("aws_vpn_up.json"), j("aws_route_table.json"), j("gcp_router.json"), AWS, GCP)
    assert r["ok"] and r["redundant"], f"両方のトンネルで道を教え合えている：{r}"
    r = s.report(j("aws_vpn_one_down.json"), j("aws_route_table.json"), j("gcp_router.json"), AWS, GCP)
    assert r["ok"] and not r["redundant"] and r["aws_tunnels_up"] == 1, f"1本だけでも通じるが、予備がない：{r}"


def test_4_範囲が違えば通じない():
    s = load("status")
    r = s.report(j("aws_vpn_up.json"), j("aws_route_table.json"), j("gcp_router.json"), AWS, "10.99.0.0/24")
    assert not r["ok"], "相手の範囲を教わっていなければ、ok は False"
