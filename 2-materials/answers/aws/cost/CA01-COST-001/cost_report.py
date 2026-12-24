"""請求の明細を、タグでチームごと・環境ごとに分ける（CA01-COST-001-H2）。

使い方：python cost_report.py ../data/cur_2027-10.csv --key team
"""

import argparse
import csv
import json
import sys

UNTAGGED = "(タグなし)"
REQUIRED = ("team", "env", "owner")


def load(path):
    """CUR 2.0 に似せた CSV を読む。タグは「user_」を外し、キーを小文字にそろえない（そろえるのは normalize）。"""
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            tags = {k.removeprefix("user_"): v for k, v in json.loads(r["resource_tags"] or "{}").items()}
            rows.append({"service": r["line_item_product_code"], "resource": r["line_item_resource_id"],
                         "usage": r["line_item_usage_type"], "cost": float(r["line_item_unblended_cost"]),
                         "tags": tags})
    return rows


def normalize(tags, aliases):
    """表記ゆれのキー（Team・チーム など）を、決めたキーにそろえる。"""
    return {aliases.get(k, k): v for k, v in tags.items()}


def by_tag(rows, key):
    """タグの値ごとの合計（小数2桁）。タグがなければ UNTAGGED。"""
    out = {}
    for r in rows:
        v = r["tags"].get(key) or UNTAGGED
        out[v] = round(out.get(v, 0.0) + r["cost"], 2)
    return out


def missing_tags(rows, required=REQUIRED):
    """決めたタグがそろっていないリソース（名前のあるものだけ）を、重ならないように並べて返す。"""
    return sorted({r["resource"] for r in rows if r["resource"] and any(not r["tags"].get(k) for k in required)})


def allocate(totals, shared=("shared", UNTAGGED)):
    """共通の費用とタグのない費用を、ほかの値の合計の割合で配る（小数2桁）。"""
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
    aliases = {"Team": "team", "チーム": "team", "Env": "env"}
    rows = load(a.path)
    for r in rows:
        r["tags"] = normalize(r["tags"], aliases)
    totals = by_tag(rows, a.key)
    total = sum(totals.values())
    print(f"合計 {total:,.2f} ドル（約{total * a.yen:,.0f}円）")
    for k, v in sorted(totals.items(), key=lambda x: -x[1]):
        print(f"  {k:12} {v:10,.2f}")
    share = totals.get(UNTAGGED, 0) / total * 100
    print(f"タグなし：{share:.1f}%")
    print("配ったあと：", json.dumps(allocate(totals), ensure_ascii=False))
    print("タグがそろっていない：", ", ".join(missing_tags(rows)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
