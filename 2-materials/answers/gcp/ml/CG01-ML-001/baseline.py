"""ベースライン（先週の同じ曜日の数）で、最後の28日を予測したときの誤差を測る。

使い方：python baseline.py ../data/sales_daily.csv
標準ライブラリだけで動く。
"""

import csv
import sys
from collections import defaultdict
from datetime import date, timedelta


def wape(actual, pred):
    """WAPE（%）＝ 誤差の絶対値の合計 ÷ 実際の数の合計 × 100。実際の合計が0なら None。"""
    total = sum(actual)
    if total == 0:
        return None
    return sum(abs(a - p) for a, p in zip(actual, pred)) / total * 100


def load(path):
    """CSV を読み、{(店, 商品): {日付: 数}} と、休みの日の集合 {(店, 日付)} を返す。"""
    series = defaultdict(dict)
    by_store_day = defaultdict(list)
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            d = date.fromisoformat(r["date"])
            q = int(r["qty"])
            series[(r["store_id"], r["item"])][d] = q
            by_store_day[(r["store_id"], d)].append(q)
    closed = {k for k, qs in by_store_day.items() if all(q == 0 for q in qs)}
    return series, closed


def seasonal_naive(series, day, lag=7):
    """先週の同じ曜日（lag 日前）の数。なければ None。"""
    return series.get(day - timedelta(days=lag))


def evaluate(path, test_days=28, lag=7):
    """最後の test_days 日を、ベースラインで予測したときの WAPE を返す。

    休みの日（その店の全商品が0）と、lag 日前が休みだった日は数えない。
    """
    series, closed = load(path)
    last = max(d for s in series.values() for d in s)
    start = last - timedelta(days=test_days - 1)
    rows = []  # (商品, 実際, 予測)
    for (store, item), s in series.items():
        for d, q in s.items():
            if d < start or (store, d) in closed or (store, d - timedelta(days=lag)) in closed:
                continue
            p = seasonal_naive(s, d, lag)
            if p is None:
                continue
            rows.append((item, q, p))
    result = {"test_start": start.isoformat(), "test_end": last.isoformat(), "rows": len(rows),
              "overall": round(wape([r[1] for r in rows], [r[2] for r in rows]), 1), "by_item": {}}
    for item in sorted({r[0] for r in rows}):
        sub = [r for r in rows if r[0] == item]
        result["by_item"][item] = round(wape([r[1] for r in sub], [r[2] for r in sub]), 1)
    return result


if __name__ == "__main__":
    r = evaluate(sys.argv[1] if len(sys.argv) > 1 else "../data/sales_daily.csv")
    print(f"テストの期間 {r['test_start']}〜{r['test_end']}（{r['rows']}行）")
    print(f"ベースラインの WAPE：全体 {r['overall']}%")
    for item, v in r["by_item"].items():
        print(f"  {item}: {v}%")
