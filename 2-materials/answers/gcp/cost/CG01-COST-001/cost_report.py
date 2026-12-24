"""請求の明細を、ラベルでチームごと・環境ごとに分ける（CG01-COST-001-H2）。

使い方：python cost_report.py ../data/billing_2027-10.csv --key team
"""

import argparse
import csv
import json
import sys

UNLABELED = "(ラベルなし)"
REQUIRED = ("team", "env", "owner")


def load(path):
    """BigQuery への書き出しに似せた CSV を読む。費用は cost に credits（負の値）を足したもの。"""
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            labels = {x["key"]: x["value"] for x in json.loads(r["labels"] or "[]")}
            rows.append({"service": r["service_description"], "resource": r["resource_name"],
                         "sku": r["sku_description"], "cost": round(float(r["cost"]) + float(r["credits"]), 2),
                         "labels": labels})
    return rows


def normalize(labels, aliases):
    """表記ゆれのキー（teamname・チーム など）を、決めたキーにそろえる。"""
    return {aliases.get(k, k): v for k, v in labels.items()}


def by_label(rows, key):
    """ラベルの値ごとの合計（小数2桁）。ラベルがなければ UNLABELED。"""
    out = {}
    for r in rows:
        v = r["labels"].get(key) or UNLABELED
        out[v] = round(out.get(v, 0.0) + r["cost"], 2)
    return out


def missing_labels(rows, required=REQUIRED):
    """決めたラベルがそろっていないリソース（名前のあるものだけ）を、重ならないように並べて返す。"""
    return sorted({r["resource"] for r in rows if r["resource"] and any(not r["labels"].get(k) for k in required)})


def allocate(totals, shared=("shared", UNLABELED)):
    """共通の費用とラベルのない費用を、ほかの値の合計の割合で配る（小数2桁）。"""
    direct = {k: v for k, v in totals.items() if k not in shared}
    pool = sum(v for k, v in totals.items() if k in shared)
    base = sum(direct.values())
    return {k: round(v + pool * v / base, 2) for k, v in direct.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--key", default="team")
    ap.add_argument("--yen", type=float, default=150.0, help="1ドルの円")
    a = ap.parse_args()
    aliases = {"teamname": "team", "チーム": "team"}
    rows = load(a.path)
    for r in rows:
        r["labels"] = normalize(r["labels"], aliases)
    totals = by_label(rows, a.key)
    total = sum(totals.values())
    print(f"合計 {total:,.2f} ドル（約{total * a.yen:,.0f}円）")
    for k, v in sorted(totals.items(), key=lambda x: -x[1]):
        print(f"  {k:12} {v:10,.2f}")
    share = totals.get(UNLABELED, 0) / total * 100
    print(f"ラベルなし：{share:.1f}%")
    print("配ったあと：", json.dumps(allocate(totals), ensure_ascii=False))
    print("ラベルがそろっていない：", ", ".join(missing_labels(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
