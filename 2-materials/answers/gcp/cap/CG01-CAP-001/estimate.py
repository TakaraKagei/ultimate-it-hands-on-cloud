"""提案の見積もり：月の費用と、山のときの同時に処理する数（CG01-CAP-001-H2）。

使い方：python estimate.py proposal.yml ../data/prices.yml
"""

import math
import sys

import yaml


def requests(traffic):
    """ルートごとの月の回数。"""
    r = traffic["reservations"]
    return {"reserve": r, "view": r * traffic["views_per_reservation"],
            "lookup": traffic["lookups"], "cancel": traffic["cancels"]}


def cost_items(inputs, prices):
    """費用の項目ごとの月額（ドル、小数4桁）。"""
    req = requests(inputs["traffic"])
    n = sum(req.values())
    run, fs = inputs["run"], inputs["firestore"]
    sec = run["avg_ms"] / 1000
    reads = (req["reserve"] * fs["reads_per_reserve"] + req["view"] * fs["reads_per_view"]
             + req["lookup"] * fs["reads_per_lookup"] + req["cancel"] * fs["reads_per_cancel"])
    writes = req["reserve"] * fs["writes_per_reserve"] + req["cancel"] * fs["writes_per_cancel"]
    log_gib = n * inputs["logs"]["kb_per_request"] / 1024 / 1024
    items = {
        "run": n * (prices["run_request"] + sec * (run["vcpu"] * prices["run_vcpu_second"]
                                                   + run["memory_gib"] * prices["run_gib_second"])),
        "firestore": reads * prices["firestore_read"] + writes * prices["firestore_write"],
        "logs": log_gib * prices["logs_ingest_gib"],
        "alerts": inputs["alert_policies"] * prices["alert_policy_month"],
    }
    return {k: round(v, 4) for k, v in items.items()}


def total_yen(items, prices):
    """合計を円で（整数に丸める）。"""
    return round(sum(items.values()) * prices["yen_per_usd"])


def peak_concurrency(rps, avg_ms):
    """山のときに、同時に処理する数（切り上げ）。"""
    return math.ceil(rps * avg_ms / 1000)


def main():
    with open(sys.argv[1], encoding="utf-8") as f:
        p = yaml.safe_load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        prices = yaml.safe_load(f)
    items = cost_items(p["estimate_inputs"], prices)
    for k, v in items.items():
        print(f"  {k:10} {v:8.4f} ドル")
    yen = total_yen(items, prices)
    budget = p["requirements"]["non_functional"]["budget_yen_per_month"]
    print(f"合計 約{yen}円 / 予算 {budget}円")
    conc = peak_concurrency(p["requirements"]["non_functional"]["peak_rps"], p["estimate_inputs"]["run"]["avg_ms"])
    print(f"山のときに同時に処理する数：約{conc}")
    return 0 if yen <= budget else 1


if __name__ == "__main__":
    sys.exit(main())
