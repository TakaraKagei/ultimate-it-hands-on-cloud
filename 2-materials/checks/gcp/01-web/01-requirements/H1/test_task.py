"""CG01-WEB-001-H1 のチェック内容（月ごとの使用量と、Cloud CDN の費用の見積もり）。"""

import tempfile
from pathlib import Path

import pytest

from helpers import TARGET, load, load_yaml

PROFILE = {"requests_per_view": 8, "kb_per_view": 600}
PRICING = {
    "usd_jpy": 155, "gib_per_gb": 0.931323,
    "cdn": {"egress_usd_per_gib": 0.09, "cache_fill_usd_per_gib": 0.02, "lookup_usd_per_10k": 0.0075},
    "load_balancer": {"forwarding_rules_usd_per_hour": 0.025, "hours_per_month": 730},
}


def est():
    return load("estimate")


def test_1_CSVを読む():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "pv.csv"
        p.write_text("date,pageviews\n2026-07-13,1000\n2026-07-14,300000\n", encoding="utf-8")
        rows = est().load_pageviews(str(p))
    assert list(rows) == [("2026-07-13", 1000), ("2026-07-14", 300000)], "load_pageviews は (日付, ページビューの整数) のリストを返そう"


def test_2_月ごとにまとめる():
    rows = [("2026-06-30", 1000), ("2026-07-01", 2000), ("2026-07-02", 3000)]
    usage = est().monthly_usage(rows, PROFILE)
    assert set(usage) == {"2026-06", "2026-07"}, "月（YYYY-MM）ごとにまとめよう"
    jul = usage["2026-07"]
    assert jul["views"] == 5000
    assert jul["requests"] == 40000, "リクエスト数 = ページビュー × requests_per_view"
    assert jul["transfer_gb"] == pytest.approx(3.0), "転送量（GB）= ページビュー × kb_per_view ÷ 1,000,000"


def test_3_CDNの費用を計算する():
    f = est().cdn_usd
    month = {"requests": 1_000_000, "transfer_gb": 100.0}
    gib = 100 * 0.931323
    expected = gib * 0.09 + gib * 0.1 * 0.02 + 100 * 0.0075
    assert f(month, PRICING, 0.9) == pytest.approx(expected), "転送（GBをGiBに直す）・キャッシュにない分（1−ヒット率）の取りに行く量・リクエスト（1万件あたり）の3つを足そう"
    assert f(month, PRICING, 1.0) < f(month, PRICING, 0.5), "ヒット率が高いほど、配信元から取りに行く量が減って安くなるはず"


def test_4_使わなくてもかかる費用():
    assert est().fixed_usd(PRICING) == pytest.approx(0.025 * 730), "転送ルールは、置いておくだけで時間の料金がかかる（時間単価 × 1か月の時間）"


def test_5_本物の資料で見積もる():
    rows = est().load_pageviews(str(TARGET / "pageviews.csv"))
    usage = est().monthly_usage(rows, PROFILE)
    assert len(usage) == 12, "pageviews.csv は1年分（12か月）"
    pricing = load_yaml("pricing.yml")
    quiet = min(usage.values(), key=lambda m: m["requests"])
    total = (est().cdn_usd(quiet, pricing, 0.9) + est().fixed_usd(pricing)) * pricing["usd_jpy"]
    assert total > 3000, "いちばん少ない月でも、R6（月3,000円）を超える。この数字を設計で使おう"
