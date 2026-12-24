"""負荷試験（CA01-CAP-003-H1）。
  rush：同じ枠に一度にたくさん予約を送り、枠を超えないことを確かめる
  peak：RFP のいちばん多いとき（毎秒20件）を続け、応答の速さと誤りを確かめる

使い方：
  python loadtest.py --url https://xxxx.execute-api.ap-northeast-1.amazonaws.com/ \
      --date 2028-04-05 --area west --n 100 --workers 8 --rps 20 --seconds 30
"""

import argparse
import json
import math
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor


def percentile(values, p):
    """近い順位の方法の百分位（p は 0〜100）。空なら 0。"""
    if not values:
        return 0
    s = sorted(values)
    k = max(1, math.ceil(p / 100 * len(s)))
    return s[k - 1]


def call(method, url, body=None, timeout=10):
    """1回呼んで (状態コード, ミリ秒) を返す。つながらなければ状態コードは 0。"""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"content-type": "application/json"})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            r.read()
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except (urllib.error.URLError, TimeoutError):
        code = 0
    return code, round((time.perf_counter() - t) * 1000, 1)


def summarize(results):
    """[(状態コード, ミリ秒), ...] をまとめる。"""
    by = {}
    for code, _ in results:
        by[str(code)] = by.get(str(code), 0) + 1
    ms = [m for _, m in results]
    bad = sum(n for c, n in by.items() if c == "0" or c.startswith("5"))
    return {"count": len(results), "by_status": dict(sorted(by.items())), "p50_ms": percentile(ms, 50),
            "p95_ms": percentile(ms, 95), "error_rate": round(bad / len(results), 4) if results else 0.0}


def check(rush, peak, capacity, slo_ms):
    """試験の結果から、問題を返す（なければ空）。"""
    problems = []
    accepted = rush["by_status"].get("201", 0)
    if accepted > capacity:
        problems.append(f"OVERSOLD：{accepted}件を受け付けた（枠は{capacity}）")
    if rush["count"] >= capacity and accepted < capacity:
        problems.append(f"UNDERSOLD：{accepted}件しか受け付けていない（枠は{capacity}）")
    for name, s in (("rush", rush), ("peak", peak)):
        if s["error_rate"] > 0:
            problems.append(f"ERRORS：{name} で {s['by_status']}")
        if s["by_status"].get("429"):
            problems.append(f"THROTTLED：{name} で 429 が {s['by_status']['429']}件")
    if peak["p95_ms"] > slo_ms:
        problems.append(f"SLOW：peak の p95 が {peak['p95_ms']}ms")
    return problems


def rush_test(base, date, area, n, workers):
    """同じ枠に n 件の予約を、workers 本で同時に送る。"""
    body = {"date": date, "area": area, "items": 1}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(lambda _: call("POST", f"{base}/reservations", body), range(n)))


def peak_test(base, date, rps, seconds):
    """毎秒 rps 件の空きの確認を、seconds 秒続ける（決まった間隔で送り出す）。"""
    total = rps * seconds
    with ThreadPoolExecutor(max_workers=max(4, rps)) as ex:
        start = time.perf_counter()
        futures = []
        for i in range(total):
            wait = start + i / rps - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            futures.append(ex.submit(call, "GET", f"{base}/slots?date={date}"))
        return [f.result() for f in futures]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--area", default="west")
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rps", type=int, default=20)
    ap.add_argument("--seconds", type=int, default=30)
    ap.add_argument("--capacity", type=int, default=40)
    ap.add_argument("--slo-ms", type=int, default=1000)
    a = ap.parse_args()
    base = a.url.rstrip("/")
    rush = summarize(rush_test(base, a.date, a.area, a.n, a.workers))
    peak = summarize(peak_test(base, a.date, a.rps, a.seconds))
    out = {"rush": rush, "peak": peak, "problems": check(rush, peak, a.capacity, a.slo_ms)}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 1 if out["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
