"""2つのクラウドの VPN が、道を教え合えているかをまとめる（CA01-NET-003）。

使い方：
  python status.py --vpn-connection vpn-… --route-table uitho-yama-vpn-aws --router uitho-yama-vpn \
                   --aws-cidr 10.16.0.0/16 --gcp-cidr 10.21.0.0/22
終了コード：0＝両方のトンネルで道を教え合えている、2＝通じるが1本だけ、1＝通じない
"""

import argparse
import json
import subprocess
import sys


def aws_tunnels(vpn):
    """describe-vpn-connections の結果から、トンネルごとの {status, routes}。"""
    tel = vpn["VpnConnections"][0]["VgwTelemetry"]
    return [{"status": t["Status"], "routes": t["AcceptedRouteCount"]} for t in tel]


def aws_propagated(rt):
    """describe-route-tables の結果から、BGP で教わってルート表に入った宛先。"""
    routes = rt["RouteTables"][0]["Routes"]
    return sorted(r["DestinationCidrBlock"] for r in routes
                  if r.get("Origin") == "EnableVgwRoutePropagation" and r.get("State") == "active")


def gcp_peers(router):
    """routers get-status の結果から、BGP の相手ごとの {name, state, learned}。"""
    peers = router["result"].get("bgpPeerStatus", [])
    return [{"name": p["name"], "state": p.get("state", "?"), "learned": p.get("numLearnedRoutes", 0)} for p in peers]


def gcp_learned(router):
    """Cloud Router が BGP で教わった宛先。"""
    best = router["result"].get("bestRoutesForRouter", [])
    return sorted({r["destRange"] for r in best if r.get("routeType") == "BGP"})


def report(vpn, rt, router, aws_cidr, gcp_cidr):
    tunnels = aws_tunnels(vpn)
    peers = gcp_peers(router)
    up = sum(1 for t in tunnels if t["status"] == "UP" and t["routes"] > 0)
    established = sum(1 for p in peers if p["state"] == "Established" and p["learned"] > 0)
    result = {
        "aws_tunnels_up": up,
        "gcp_sessions_up": established,
        "aws_knows_gcp": gcp_cidr in aws_propagated(rt),
        "gcp_knows_aws": aws_cidr in gcp_learned(router),
    }
    result["ok"] = result["aws_knows_gcp"] and result["gcp_knows_aws"]
    result["redundant"] = result["ok"] and up >= 2 and established >= 2
    return result


def run_json(cmd):
    return json.loads(subprocess.run(cmd, check=True, capture_output=True, text=True).stdout)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--vpn-connection", required=True)
    ap.add_argument("--route-table", required=True, help="ルート表の Name タグ")
    ap.add_argument("--router", required=True)
    ap.add_argument("--region", default="asia-northeast1")
    ap.add_argument("--aws-cidr", required=True)
    ap.add_argument("--gcp-cidr", required=True)
    a = ap.parse_args(argv)
    vpn = run_json(["aws", "ec2", "describe-vpn-connections", "--vpn-connection-ids", a.vpn_connection])
    rt = run_json(["aws", "ec2", "describe-route-tables", "--filters", f"Name=tag:Name,Values={a.route_table}"])
    router = run_json(["gcloud", "compute", "routers", "get-status", a.router, "--region", a.region, "--format=json"])
    r = report(vpn, rt, router, a.aws_cidr, a.gcp_cidr)
    for k, v in r.items():
        print(f"{k}: {v}")
    return 0 if r["redundant"] else 2 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
