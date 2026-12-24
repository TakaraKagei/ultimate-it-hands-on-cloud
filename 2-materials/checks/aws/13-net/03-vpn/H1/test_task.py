"""CA01-NET-003-H1 のチェック内容（AWS と Google Cloud を、BGP で道を教え合う VPN でつなぐ）。"""

import ipaddress
import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def default(name):
    v = flat(read("infra/variables.tf"))
    m = re.search(r'variable "' + name + r'" \{.*?default = "?([^"\s}]+)"?', v)
    assert m, f"variables.tf に {name} の変数と既定の値を書こう"
    return m.group(1)


def test_1_2つのクラウドの範囲():
    a, g = ipaddress.ip_network(default("aws_cidr")), ipaddress.ip_network(default("gcp_cidr"))
    assert not a.overlaps(g), f"AWS（{a}）と Google Cloud（{g}）の範囲が重なっている。01 の計画から、別の範囲を取ろう"
    assert default("aws_asn") != default("gcp_asn"), "BGP の番号（ASN）は、2つのクラウドで別にする"


def test_2_AWS側():
    v = flat(read("infra/vpn.tf"))
    assert "aws_vpn_gateway" in v and "amazon_side_asn = var.aws_asn" in v, "仮想プライベートゲートウェイに、AWS 側の ASN を"
    assert "aws_customer_gateway" in v and "bgp_asn = var.gcp_asn" in v and "vpn_interfaces[0].ip_address" in v, \
        "カスタマーゲートウェイは、Google Cloud の HA VPN ゲートウェイの口のアドレスと、相手の ASN"
    assert "static_routes_only = false" in v, "固定のルートではなく、BGP で道を教え合う（static_routes_only = false）"
    a = flat(read("infra/aws.tf"))
    assert "aws_vpn_gateway_route_propagation" in a, "BGP で教わった道を、ルート表に入れよう（ルートの伝播）"


def test_3_GoogleCloud側():
    v = flat(read("infra/vpn.tf"))
    assert "google_compute_ha_vpn_gateway" in v and 'redundancy_type = "TWO_IPS_REDUNDANCY"' in v, \
        "HA VPN ゲートウェイと、AWS の2本のトンネルを表す外部 VPN ゲートウェイ（TWO_IPS_REDUNDANCY）"
    assert "tunnel1_address" in v and "tunnel2_address" in v, "AWS の2本のトンネルの外側のアドレスを使おう"
    assert "google_compute_router" in v and "asn = var.gcp_asn" in v, "Cloud Router に、Google Cloud 側の ASN"
    assert "tunnel1_preshared_key" in v and "ike_version = 2" in v, "事前共有鍵は AWS が作ったものを使い、IKEv2 にそろえる"
    assert "_cgw_inside_address" in v and "_vgw_inside_address" in v and "peer_asn = var.aws_asn" in v, \
        "BGP のアドレスは、AWS が決めた内側のアドレス（Google Cloud 側＝cgw、AWS 側＝vgw）"
    assert "google_compute_router_peer" in v and "google_compute_router_interface" in v, "トンネルごとに、口と BGP の相手を作ろう"


def test_4_相手からだけ入れる():
    a, g = flat(read("infra/aws.tf")), flat(read("infra/gcp.tf"))
    assert "cidr_ipv4 = var.gcp_cidr" in a and "associate_public_ip_address = false" in a, \
        "AWS のサーバーは、Google Cloud の範囲からだけ入れ、外の IP アドレスを持たせない"
    assert "source_ranges = [var.aws_cidr]" in g and "access_config" not in g, \
        "Google Cloud のサーバーは、AWS の範囲からだけ入れ、外の IP アドレスを持たせない"
    assert "0.0.0.0/0" not in a + g, "どこからでも入れる規則は作らない"
