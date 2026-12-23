"""みなと市 防災情報サイトの、月ごとの使用量と Cloud CDN の費用を見積もる。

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


def cdn_usd(month, pricing, hit_ratio):
    """Cloud CDN の、1か月の使った量の費用（米ドル）。

    転送（GiB）× 単価 ＋ キャッシュにない分の取りに行く量 × 単価 ＋ リクエスト ÷ 1万 × 単価
    """
    cdn = pricing["cdn"]
    gib = month["transfer_gb"] * pricing["gib_per_gb"]
    return (gib * cdn["egress_usd_per_gib"]
            + gib * (1 - hit_ratio) * cdn["cache_fill_usd_per_gib"]
            + month["requests"] / 10_000 * cdn["lookup_usd_per_10k"])


def fixed_usd(pricing):
    """使わなくてもかかる、1か月の費用（米ドル）。転送ルールは、置いておくだけで時間の料金がかかる。"""
    lb = pricing["load_balancer"]
    return lb["forwarding_rules_usd_per_hour"] * lb["hours_per_month"]


def main(pv_path, profile_path, pricing_path, hit_ratio="0.9"):
    rows = load_pageviews(pv_path)
    with open(profile_path, encoding="utf-8") as f:
        profile = yaml.safe_load(f)
    with open(pricing_path, encoding="utf-8") as f:
        pricing = yaml.safe_load(f)
    hit = float(hit_ratio)
    usage = monthly_usage(rows, profile)
    fixed = fixed_usd(pricing)
    print(f"{'月':<8}{'PV':>10}{'リクエスト':>12}{'GB':>8}{'CDN$':>8}{'固定$':>8}{'合計円':>9}")
    for name, m in sorted(usage.items()):
        cdn = cdn_usd(m, pricing, hit)
        print(f"{name:<8}{m['views']:>10,}{m['requests']:>12,}{m['transfer_gb']:>8.1f}"
              f"{cdn:>8.2f}{fixed:>8.2f}{(cdn + fixed) * pricing['usd_jpy']:>9,.0f}")
    peak_date, peak_views = max(rows, key=lambda r: r[1])
    normal = sorted(v for _, v in rows)[len(rows) // 2]
    print(f"いちばん多い日：{peak_date} {peak_views:,} PV（ふつうの日の約{peak_views / normal:.0f}倍）")


if __name__ == "__main__":
    main(*sys.argv[1:5])
