"""使っていないリソースを見つけ、月にいくら減らせるかを出す（CG01-COST-002-H2）。

使い方：
  python waste.py --inventory ../data/inventory.json     # 書き出した一覧から
  python waste.py --project <プロジェクトID>              # 自分のプロジェクトから（project=uitho-cloud のものだけ）
"""

import argparse
import json
import subprocess
import sys
from datetime import date

PRICES = {"pd_standard_gb_month": 0.052, "pd_balanced_gb_month": 0.13, "snapshot_gb_month": 0.064,
          "idle_ip_hour": 0.015, "hours_per_month": 730}
GIB = 1024 ** 3


def as_date(v):
    """'2026-03-02T10:00:00.000-07:00' を date にする（日付の部分だけ使う）。"""
    return date.fromisoformat(str(v)[:10])


def last(url):
    """URL の最後の部分（.../diskTypes/pd-standard → pd-standard）。"""
    return str(url).rstrip("/").split("/")[-1]


def unattached_disks(disks, prices=PRICES):
    """どの VM にもつながっていないディスク（users がない、または空）。"""
    out = []
    for d in disks:
        if not d.get("users"):
            per_gb = prices.get(f'{last(d["type"]).replace("-", "_")}_gb_month', prices["pd_balanced_gb_month"])
            out.append({"kind": "unattached_disk", "id": d["name"], "monthly_usd": round(int(d["sizeGb"]) * per_gb, 2),
                        "action": "スナップショットを取ってから消す"})
    return out


def idle_addresses(addresses, prices=PRICES):
    """予約したまま使っていない外部 IP アドレス（EXTERNAL で RESERVED）。"""
    m = round(prices["idle_ip_hour"] * prices["hours_per_month"], 2)
    return [{"kind": "idle_address", "id": a["name"], "monthly_usd": m, "action": "解放する"}
            for a in addresses if a.get("addressType", "EXTERNAL") == "EXTERNAL" and a["status"] == "RESERVED"]


def orphan_snapshots(snapshots, disks, today, min_days=90, prices=PRICES):
    """元のディスクがもうなく、min_days 日より古いスナップショット。費用は storageBytes（実際の保存量）で。"""
    alive = {d["name"] for d in disks}
    out = []
    for s in snapshots:
        age = (as_date(today) - as_date(s["creationTimestamp"])).days
        if last(s["sourceDisk"]) not in alive and age > min_days:
            gb = int(s["storageBytes"]) / GIB
            out.append({"kind": "orphan_snapshot", "id": s["name"],
                        "monthly_usd": round(gb * prices["snapshot_gb_month"], 2), "action": "持ち主に確かめて消す"})
    return out


def idle_instances(instances, threshold=5.0, prices=PRICES):
    """2週間の CPU の平均が threshold % より低い VM。本番（env=prod）は入れない。"""
    return [{"kind": "idle_instance", "id": i["name"], "monthly_usd": round(i["hourly_usd"] * prices["hours_per_month"], 2),
             "action": "持ち主に確かめて止める"}
            for i in instances if i.get("env") != "prod" and i["cpu_avg_14d"] < threshold]


def find_all(inv, threshold=5.0, min_days=90):
    """一覧から、見つけたものを全部まとめる。大きい順。"""
    p = inv.get("prices_usd", PRICES)
    disks = inv.get("disks", [])
    found = (unattached_disks(disks, p) + idle_addresses(inv.get("addresses", []), p)
             + orphan_snapshots(inv.get("snapshots", []), inv.get("_alive", disks), inv["as_of"], min_days, p)
             + idle_instances(inv.get("instances", []), threshold, p))
    return sorted(found, key=lambda f: -f["monthly_usd"])


def gcloud_json(*args):
    out = subprocess.run(["gcloud", *args, "--format=json"], check=True, capture_output=True, text=True).stdout
    return json.loads(out or "[]")


def fetch(project):
    """自分のプロジェクトから、labels.project=uitho-cloud のものだけを集める（読むだけ）。"""
    f = "--filter=labels.project=uitho-cloud"
    p = f"--project={project}"
    return {"as_of": date.today().isoformat(), "prices_usd": PRICES,
            "disks": gcloud_json("compute", "disks", "list", p, f),
            "snapshots": gcloud_json("compute", "snapshots", "list", p, f),
            "addresses": gcloud_json("compute", "addresses", "list", p, f),
            "instances": [],
            "_alive": gcloud_json("compute", "disks", "list", p)}


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--inventory")
    g.add_argument("--project")
    ap.add_argument("--min-days", type=int, default=90)
    a = ap.parse_args()
    if a.inventory:
        with open(a.inventory, encoding="utf-8") as fh:
            inv = json.load(fh)
    else:
        inv = fetch(a.project)
    found = find_all(inv, min_days=a.min_days)
    total = round(sum(x["monthly_usd"] for x in found), 2)
    print(json.dumps({"found": found, "monthly_usd": total}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
