"""使っていないリソースを見つけ、月にいくら減らせるかを出す（CA01-COST-002-H2）。

使い方：
  python waste.py --inventory ../data/inventory.json     # 書き出した一覧から
  python waste.py --region ap-northeast-1                # 自分のアカウントから（project=uitho-cloud のものだけ）
"""

import argparse
import json
import sys
from datetime import date, datetime

PRICES = {"gp2_gb_month": 0.12, "gp3_gb_month": 0.096, "snapshot_gb_month": 0.05,
          "idle_ip_hour": 0.005, "hours_per_month": 730}


def as_date(v):
    """'2026-03-02T01:00:00Z' や datetime を date にする。"""
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    return date.fromisoformat(str(v)[:10])


def unattached_volumes(volumes, prices=PRICES):
    """どのサーバーにもつながっていないボリューム（State が available）。"""
    out = []
    for v in volumes:
        if v["State"] == "available":
            per_gb = prices.get(f'{v["VolumeType"]}_gb_month', prices["gp3_gb_month"])
            out.append({"kind": "unattached_volume", "id": v["VolumeId"], "monthly_usd": round(v["Size"] * per_gb, 2),
                        "action": "スナップショットを取ってから消す"})
    return out


def idle_addresses(addresses, prices=PRICES):
    """どこにもつながっていない Elastic IP アドレス（AssociationId がない）。"""
    m = round(prices["idle_ip_hour"] * prices["hours_per_month"], 2)
    return [{"kind": "idle_address", "id": a["AllocationId"], "monthly_usd": m, "action": "解放する"}
            for a in addresses if not a.get("AssociationId")]


def orphan_snapshots(snapshots, volumes, today, min_days=90, prices=PRICES):
    """元のボリュームがもうなく、min_days 日より古いスナップショット。費用は VolumeSize での上限の見積もり。"""
    alive = {v["VolumeId"] for v in volumes}
    out = []
    for s in snapshots:
        age = (as_date(today) - as_date(s["StartTime"])).days
        if s["VolumeId"] not in alive and age > min_days:
            out.append({"kind": "orphan_snapshot", "id": s["SnapshotId"],
                        "monthly_usd": round(s["VolumeSize"] * prices["snapshot_gb_month"], 2),
                        "action": "持ち主に確かめて消す"})
    return out


def gp2_to_gp3(volumes, prices=PRICES):
    """使っている gp2 のボリューム。gp3 に変えると、同じ大きさで安くなる（止めずに変えられる）。"""
    diff = prices["gp2_gb_month"] - prices["gp3_gb_month"]
    return [{"kind": "gp2_to_gp3", "id": v["VolumeId"], "monthly_usd": round(v["Size"] * diff, 2),
             "action": "gp3 に変える"}
            for v in volumes if v["State"] == "in-use" and v["VolumeType"] == "gp2"]


def idle_instances(instances, threshold=5.0, prices=PRICES):
    """2週間の CPU の平均が threshold % より低いサーバー。本番（env=prod）は入れない。"""
    out = []
    for i in instances:
        if i.get("env") != "prod" and i["cpu_avg_14d"] < threshold:
            out.append({"kind": "idle_instance", "id": i["InstanceId"],
                        "monthly_usd": round(i["hourly_usd"] * prices["hours_per_month"], 2),
                        "action": "持ち主に確かめて止める"})
    return out


def find_all(inv, threshold=5.0, min_days=90):
    """一覧から、見つけたものを全部まとめる。大きい順。"""
    p = inv.get("prices_usd", PRICES)
    vols = inv.get("volumes", [])
    found = (unattached_volumes(vols, p) + idle_addresses(inv.get("addresses", []), p)
             + orphan_snapshots(inv.get("snapshots", []), inv.get("_alive", vols), inv["as_of"], min_days, p)
             + gp2_to_gp3(vols, p) + idle_instances(inv.get("instances", []), threshold, p))
    return sorted(found, key=lambda f: -f["monthly_usd"])


def fetch(region):
    """自分のアカウントから、project=uitho-cloud のタグのものだけを集める（読むだけ）。"""
    import boto3
    ec2 = boto3.client("ec2", region_name=region)
    tag = [{"Name": "tag:project", "Values": ["uitho-cloud"]}]
    vols = ec2.describe_volumes(Filters=tag)["Volumes"]
    snaps = ec2.describe_snapshots(OwnerIds=["self"], Filters=tag)["Snapshots"]
    addrs = ec2.describe_addresses(Filters=tag)["Addresses"]
    all_vols = [{"VolumeId": v["VolumeId"]} for v in ec2.describe_volumes()["Volumes"]]
    return {"as_of": date.today().isoformat(), "prices_usd": PRICES, "volumes": vols, "snapshots": snaps,
            "addresses": addrs, "instances": [], "_alive": all_vols}


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--inventory")
    g.add_argument("--region")
    ap.add_argument("--min-days", type=int, default=90)
    a = ap.parse_args()
    if a.inventory:
        with open(a.inventory, encoding="utf-8") as f:
            inv = json.load(f)
    else:
        inv = fetch(a.region)
    found = find_all(inv, min_days=a.min_days)
    total = round(sum(f["monthly_usd"] for f in found), 2)
    print(json.dumps({"found": found, "monthly_usd": total}, ensure_ascii=False, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
