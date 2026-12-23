"""CA01-WEB-001-H1 のチェック内容（月ごとの使用量と、CloudFront の費用の見積もり）。"""

import tempfile
from pathlib import Path

import pytest

from helpers import TARGET, load

PROFILE = {"requests_per_view": 8, "kb_per_view": 600}
PAYG = {"free_transfer_gb": 1000, "free_requests": 10_000_000, "transfer_usd_per_gb": 0.114, "https_usd_per_10k_requests": 0.0120}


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


def test_3_従量課金は無料枠を引いてから計算する():
    f = est().payg_usd
    assert f({"requests": 9_000_000, "transfer_gb": 900.0}, PAYG) == pytest.approx(0), "無料枠の中なら 0 ドル"
    # 転送 1,100 GB（100 GB 超え）とリクエスト 1,100万（100万超え）
    got = f({"requests": 11_000_000, "transfer_gb": 1100.0}, PAYG)
    assert got == pytest.approx(100 * 0.114 + 100 * 0.0120), "超えた分だけに単価を掛けよう（リクエストは1万件あたりの単価）"


def test_4_定額プランの枠に対する割合():
    f = est().plan_ratio
    plan = {"requests": 1_000_000, "transfer_gb": 100}
    assert f({"requests": 500_000, "transfer_gb": 80.0}, plan) == pytest.approx(0.8), "リクエストと転送量の、割合の大きいほうを返そう"
    assert f({"requests": 3_000_000, "transfer_gb": 10.0}, plan) == pytest.approx(3.0)


def test_5_本物の資料で見積もる():
    work = TARGET
    rows = est().load_pageviews(str(work / "pageviews.csv"))
    usage = est().monthly_usage(rows, PROFILE)
    assert len(usage) == 12, "pageviews.csv は1年分（12か月）"
    worst = max(usage.values(), key=lambda m: m["requests"])
    free = {"requests": 1_000_000, "transfer_gb": 100}
    assert est().plan_ratio(worst, free) > 3, "いちばん多い月は、無料プランの枠の3倍を超える（設計の判断に使う）"
