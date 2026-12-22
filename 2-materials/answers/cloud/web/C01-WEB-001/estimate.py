"""みなと市 防災情報サイトの、月ごとの使用量と CloudFront の費用を見積もる。

    python estimate.py pageviews.csv page_profile.yml pricing.yml
"""

import csv
import sys

import yaml


def load_pageviews(path):
    """CSV（date,pageviews）を読み、(日付の文字列, ページビュー) のリストを返す。"""
    with open(path, encoding="utf-8") as f:
        return [(row["date"], int(row["pageviews"])) for row in csv.DictReader(f)]


def monthly_usage(rows, profile):
    """月（"YYYY-MM"）ごとに、ページビュー・リクエスト数・転送量（GB）をまとめる。

    リクエスト数 = ページビュー × requests_per_view
    転送量（GB） = ページビュー × kb_per_view ÷ 1,000,000（1 GB = 1,000,000 KB）
    """
    usage = {}
    for date, views in rows:
        month = date[:7]
        m = usage.setdefault(month, {"views": 0, "requests": 0, "transfer_gb": 0.0})
        m["views"] += views
        m["requests"] += views * profile["requests_per_view"]
        m["transfer_gb"] += views * profile["kb_per_view"] / 1_000_000
    return usage


def payg_usd(month, payg):
    """従量課金（pay-as-you-go）の、1か月の費用（米ドル）。無料枠を引いてから計算する。"""
    extra_gb = max(0.0, month["transfer_gb"] - payg["free_transfer_gb"])
    extra_requests = max(0, month["requests"] - payg["free_requests"])
    return extra_gb * payg["transfer_usd_per_gb"] + extra_requests / 10_000 * payg["https_usd_per_10k_requests"]


def plan_ratio(month, plan):
    """定額プランの枠に対する使用量の割合。リクエストと転送量の、大きいほうを返す（1.0 で枠ちょうど）。"""
    return max(month["requests"] / plan["requests"], month["transfer_gb"] / plan["transfer_gb"])


def main(pv_path, profile_path, pricing_path):
    rows = load_pageviews(pv_path)
    with open(profile_path, encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    with open(pricing_path, encoding="utf-8") as f:
        pricing = yaml.safe_load(f)
    plans = {p["name"]: p for p in pricing["flat_rate_plans"]}
    usage = monthly_usage(rows, profile)

    print(f"{'月':<8}{'PV':>10}{'リクエスト':>12}{'GB':>8}{'従量$':>8}{'free枠':>8}{'pro枠':>8}")
    for name, m in sorted(usage.items()):
        print(
            f"{name:<8}{m['views']:>10,}{m['requests']:>12,}{m['transfer_gb']:>8.1f}"
            f"{payg_usd(m, pricing['pay_as_you_go']):>8.2f}"
            f"{plan_ratio(m, plans['free']):>8.2f}{plan_ratio(m, plans['pro']):>8.2f}"
        )
    peak_date, peak_views = max(rows, key=lambda r: r[1])
    normal = sorted(v for _, v in rows)[len(rows) // 2]
    print(f"いちばん多い日：{peak_date} {peak_views:,} PV（ふつうの日の約{peak_views / normal:.0f}倍）")


if __name__ == "__main__":
    main(*sys.argv[1:4])
