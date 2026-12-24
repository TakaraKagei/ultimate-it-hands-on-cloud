"""シフトくん API に負荷をかけ、10秒ごとの件数・失敗・待ち時間を表示する（CG01-K8S-003）。

使い方：python load.py IP ホスト名 秒数 [同時に送る数] [work（ミリ秒）]
  work を付けると、API が1件ごとに CPU をその時間だけ使う（HPA を動かすため）。
"""

import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request


def worker(url, host, until, out, lock):
    while time.time() < until:
        t = time.time()
        try:
            req = urllib.request.Request(url, headers={"Host": host})
            with urllib.request.urlopen(req, timeout=10) as r:
                r.read()
                code = r.status
        except urllib.error.HTTPError as e:
            code = e.code
        except OSError:
            code = 0                      # 届かない・時間切れ
        with lock:
            out.append((t, code, (time.time() - t) * 1000))


def summarize(out, start, secs, step=10):
    """out：(送った時刻, 状態コード, ミリ秒) のリスト。step 秒ごとの件数・失敗・p50・p95 を返す。"""
    rows = []
    for b in range(0, secs, step):
        xs = [x for x in out if start + b <= x[0] < start + b + step]
        ok = sorted(x[2] for x in xs if x[1] == 200)
        rows.append({"t": b, "n": len(xs), "errors": len(xs) - len(ok),
                     "p50": round(statistics.median(ok)) if ok else None,
                     "p95": round(statistics.quantiles(ok, n=20)[18]) if len(ok) >= 20 else None})
    return rows


def codes(out):
    c = {}
    for x in out:
        c[x[1]] = c.get(x[1], 0) + 1
    return c


def main(argv=None):
    argv = argv or sys.argv[1:]
    ip, host, secs = argv[0], argv[1], int(argv[2])
    conc = int(argv[3]) if len(argv) > 3 else 8
    work = int(argv[4]) if len(argv) > 4 else 0
    url = f"http://{ip}/shifts" + (f"?work={work}" if work else "")
    out, lock = [], threading.Lock()
    start = time.time()
    threads = [threading.Thread(target=worker, args=(url, host, start + secs, out, lock)) for _ in range(conc)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    for row in summarize(out, start, secs):
        print(json.dumps(row))
    print(json.dumps({"total": len(out), "codes": codes(out)}))


if __name__ == "__main__":
    main()
