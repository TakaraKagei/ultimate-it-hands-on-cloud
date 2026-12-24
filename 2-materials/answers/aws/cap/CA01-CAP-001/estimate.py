"""提案の見積もり：月の費用と、山のときの同時実行数（CA01-CAP-001-H2）。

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
    lam, ddb, logs = inputs["lambda"], inputs["dynamodb"], inputs["logs"]
    gb_s = lam["memory_mb"] / 1024 * lam["avg_ms"] / 1000
    wru = req["reserve"] * ddb["wru_per_reserve"] + req["cancel"] * ddb["wru_per_cancel"]
    rru = req["view"] * ddb["rru_per_view"] + req["lookup"] * ddb["rru_per_lookup"]
    log_gb = n * logs["kb_per_request"] / 1_000_000
    items = {
        "api": n * prices["http_api_request"],
        "lambda": n * (prices["lambda_request"] + gb_s * prices["lambda_gb_second"]),
        "dynamodb": wru * prices["dynamodb_write_unit"] + rru * prices["dynamodb_read_unit"],
        "logs": log_gb * prices["logs_ingest_gb"] + log_gb * logs["retention_months"] * prices["logs_storage_gb_month"],
        "alarms": inputs["alarms"] * prices["alarm_month"],
    }
    return {k: round(v, 4) for k, v in items.items()}


def total_yen(items, prices):
    """合計を円で（整数に丸める）。"""
    return round(sum(items.values()) * prices["yen_per_usd"])


def peak_concurrency(rps, avg_ms):
    """山のときに、同時に動く数（切り上げ）。"""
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
    conc = peak_concurrency(p["requirements"]["non_functional"]["peak_rps"], p["estimate_inputs"]["lambda"]["avg_ms"])
    print(f"山のときの同時実行：約{conc}")
    return 0 if yen <= budget else 1


if __name__ == "__main__":
    sys.exit(main())
