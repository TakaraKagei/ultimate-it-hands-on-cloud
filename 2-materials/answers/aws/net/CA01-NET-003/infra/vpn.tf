# ---------- AWS 側 ----------
# 仮想プライベートゲートウェイ：VPC の VPN の入口
resource "aws_vpn_gateway" "main" {
  vpc_id          = aws_vpc.main.id
  amazon_side_asn = var.aws_asn
  tags            = { Name = "${var.name}-vpn" }
}

# カスタマーゲートウェイ：相手（Google Cloud の HA VPN ゲートウェイの1つ目の口）
resource "aws_customer_gateway" "gcp" {
  bgp_asn    = var.gcp_asn
  ip_address = google_compute_ha_vpn_gateway.main.vpn_interfaces[0].ip_address
  type       = "ipsec.1"
  tags       = { Name = "${var.name}-vpn-gcp" }
}

# VPN の接続：AWS は、1つの接続に2本のトンネルを用意する
resource "aws_vpn_connection" "gcp" {
  vpn_gateway_id       = aws_vpn_gateway.main.id
  customer_gateway_id  = aws_customer_gateway.gcp.id
  type                 = "ipsec.1"
  static_routes_only   = false # BGP で道を教え合う
  tunnel1_ike_versions = ["ikev2"]
  tunnel2_ike_versions = ["ikev2"]
  tags                 = { Name = "${var.name}-vpn-gcp" }
}

# ---------- Google Cloud 側 ----------
resource "google_compute_ha_vpn_gateway" "main" {
  name    = "${var.name}-vpn"
  region  = "asia-northeast1"
  network = google_compute_network.main.id
}

# 相手（AWS の2本のトンネルの外側のアドレス）
resource "google_compute_external_vpn_gateway" "aws" {
  name            = "${var.name}-vpn-aws"
  redundancy_type = "TWO_IPS_REDUNDANCY"
  interface {
    id         = 0
    ip_address = aws_vpn_connection.gcp.tunnel1_address
  }
  interface {
    id         = 1
    ip_address = aws_vpn_connection.gcp.tunnel2_address
  }
}

# Cloud Router：BGP で、自分の範囲を教え、相手の範囲を教わる
resource "google_compute_router" "main" {
  name    = "${var.name}-vpn"
  region  = "asia-northeast1"
  network = google_compute_network.main.id
  bgp {
    asn = var.gcp_asn
  }
}

locals {
  tunnels = {
    t1 = {
      peer_if = 0
      address = aws_vpn_connection.gcp.tunnel1_address
      secret  = aws_vpn_connection.gcp.tunnel1_preshared_key
      gcp_ip  = aws_vpn_connection.gcp.tunnel1_cgw_inside_address
      aws_ip  = aws_vpn_connection.gcp.tunnel1_vgw_inside_address
    }
    t2 = {
      peer_if = 1
      address = aws_vpn_connection.gcp.tunnel2_address
      secret  = aws_vpn_connection.gcp.tunnel2_preshared_key
      gcp_ip  = aws_vpn_connection.gcp.tunnel2_cgw_inside_address
      aws_ip  = aws_vpn_connection.gcp.tunnel2_vgw_inside_address
    }
  }
}

resource "google_compute_vpn_tunnel" "aws" {
  for_each                        = local.tunnels
  name                            = "${var.name}-vpn-${each.key}"
  region                          = "asia-northeast1"
  vpn_gateway                     = google_compute_ha_vpn_gateway.main.id
  vpn_gateway_interface           = 0 # AWS のカスタマーゲートウェイは1つ目の口だけを知っている
  peer_external_gateway           = google_compute_external_vpn_gateway.aws.id
  peer_external_gateway_interface = each.value.peer_if
  shared_secret                   = each.value.secret
  ike_version                     = 2
  router                          = google_compute_router.main.id
}

resource "google_compute_router_interface" "aws" {
  for_each   = local.tunnels
  name       = "${var.name}-vpn-${each.key}"
  region     = "asia-northeast1"
  router     = google_compute_router.main.name
  ip_range   = "${each.value.gcp_ip}/30"
  vpn_tunnel = google_compute_vpn_tunnel.aws[each.key].name
}

resource "google_compute_router_peer" "aws" {
  for_each        = local.tunnels
  name            = "${var.name}-vpn-${each.key}"
  region          = "asia-northeast1"
  router          = google_compute_router.main.name
  interface       = google_compute_router_interface.aws[each.key].name
  peer_ip_address = each.value.aws_ip
  peer_asn        = var.aws_asn
}
