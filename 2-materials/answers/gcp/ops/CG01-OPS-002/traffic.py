"""こだまEC に、買い物客のような通信を流す（CA01-OPS-002）。

使い方：python traffic.py URL 秒数 [1秒あたりの件数]
  70% は商品の一覧（GET /products）、30% は注文（POST /checkout）。
  注文のクーポンは、なし 60%・SUMMER 30%・WELCOME 10%。
1分ごとに、件数・失敗（5xx）・p95 を1行の JSON で表示する。
"""

import json
import random
import sys
import threading
import time
import urllib.error
import urllib.request

COUPONS = [None] * 6 + ["SUMMER"] * 3 + ["WELCOME"]


def one(url):
    """1件送り、(種類, 状態コード, ミリ秒) を返す。届かなければ状態コードは 0。"""
    if random.random() < 0.7:
        kind, req = "products", urllib.request.Request(url + "/products")
    else:
        body = {"items": [{"id": random.choice(["p001", "p002", "p003", "p004", "p005"]), "qty": random.randint(1, 3)}]}
        coupon = random.choice(COUPONS)
        if coupon:
            body["coupon"] = coupon
        kind = "checkout"
        req = urllib.request.Request(url + "/checkout", data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except OSError:
        code = 0
    return kind, code, int((time.time() - t) * 1000)


def p95(ms):
    ms = sorted(ms)
    return ms[int(len(ms) * 0.95) - 1] if len(ms) >= 20 else None


def summarize(rows):
    """[(種類, 状態コード, ミリ秒)] を、種類ごとの件数・失敗・p95 にまとめる。"""
    out = {}
    for kind in ("products", "checkout"):
        r = [x for x in rows if x[0] == kind]
        out[kind] = {"n": len(r), "errors": sum(1 for x in r if x[1] >= 500 or x[1] == 0),
                     "p95": p95([x[2] for x in r if 0 < x[1] < 500])}
    return out


def main(argv=None):
    argv = argv or sys.argv[1:]
    url, secs = argv[0].rstrip("/"), int(argv[1])
    rate = float(argv[2]) if len(argv) > 2 else 5
    rows, lock, end = [], threading.Lock(), time.time() + secs

    def send():
        r = one(url)
        with lock:
            rows.append(r)

    minute = time.time()
    while time.time() < end:
        threading.Thread(target=send, daemon=True).start()
        time.sleep(random.expovariate(rate))
        if time.time() - minute >= 60:
            with lock:
                batch, rows[:] = rows[:], []
            print(json.dumps({"time": time.strftime("%H:%M:%S"), **summarize(batch)}), flush=True)
            minute = time.time()
    time.sleep(3)
    print(json.dumps({"time": time.strftime("%H:%M:%S"), **summarize(rows)}), flush=True)


if __name__ == "__main__":
    main()
