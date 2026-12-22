"""障害試験のあいだ、URL を一定の間隔で呼び続け、止まった時間を数える。

使い方：
    python probe.py http://ロードバランサーのアドレス/health --interval 0.5 --out probe.csv
    （Ctrl+C で止めると、まとめを表示する）
    python probe.py --summarize probe.csv
"""

import argparse
import csv
import time
import urllib.error
import urllib.request


def check(url, timeout=2.0):
    """1回呼んで、(状態コード, かかった秒数) を返す。つながらなければ状態コードは 0。"""
    start = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as res:
            status = res.status
    except urllib.error.HTTPError as e:
        status = e.code
    except (urllib.error.URLError, TimeoutError, OSError):
        status = 0
    return status, time.monotonic() - start


def is_ok(status):
    return 200 <= status < 400


def outages(samples):
    """samples：(時刻, 状態コード) の並び。失敗が続いた区間を (始まり, 終わり, 回数) で返す。

    終わりは、失敗のあと最初に成功した時刻（最後まで失敗なら、最後の失敗の時刻）。
    """
    result = []
    start, count = None, 0
    for t, status in samples:
        if not is_ok(status):
            if start is None:
                start, count = t, 0
            count += 1
        elif start is not None:
            result.append((start, t, count))
            start = None
    if start is not None:
        result.append((start, samples[-1][0], count))
    return result


def summarize(samples):
    total = len(samples)
    failed = sum(1 for _, s in samples if not is_ok(s))
    windows = outages(samples)
    longest = max((end - begin for begin, end, _ in windows), default=0.0)
    return {
        "total": total,
        "failed": failed,
        "success_rate": round((total - failed) / total * 100, 2) if total else 0.0,
        "outages": len(windows),
        "longest_outage_sec": round(longest, 1),
    }


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [(float(r["t"]), int(r["status"])) for r in csv.DictReader(f)]


def run(url, interval, out):
    samples = []
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t", "status", "latency_ms"])
        try:
            while True:
                t = time.time()
                status, sec = check(url)
                samples.append((t, status))
                w.writerow([f"{t:.3f}", status, round(sec * 1000)])
                f.flush()
                if not is_ok(status):
                    print(time.strftime("%H:%M:%S"), status)
                time.sleep(max(0.0, interval - sec))
        except KeyboardInterrupt:
            pass
    return samples


def main():
    p = argparse.ArgumentParser()
    p.add_argument("url", nargs="?")
    p.add_argument("--interval", type=float, default=0.5)
    p.add_argument("--out", default="probe.csv")
    p.add_argument("--summarize")
    a = p.parse_args()
    samples = load(a.summarize) if a.summarize else run(a.url, a.interval, a.out)
    s = summarize(samples)
    print(f"呼んだ回数 {s['total']}／失敗 {s['failed']}／成功率 {s['success_rate']}%")
    print(f"止まった区間 {s['outages']} 回／いちばん長い区間 {s['longest_outage_sec']} 秒")


if __name__ == "__main__":
    main()
