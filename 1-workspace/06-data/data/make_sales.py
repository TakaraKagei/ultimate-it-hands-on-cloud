"""さくら書店チェーン（架空）の売上データを作る。06章のすべてのレッスンで使う。

最初から用意してあるファイル。自分では書き換えない。
POS が毎晩送ってくるのと同じ形で、店ごと・日ごとの CSV を書き出す。
同じ引数なら、何度作っても同じデータになる（乱数の種を固定している）。

  python make_sales.py                      # 40店・2026年1月1日〜12月22日（約450万行・約470MB）
  python make_sales.py --days 31 --out out  # 小さく試す

書き出すもの（--out の下）
  sales/dt=YYYY-MM-DD/store=S001.csv   売上の明細（1行＝1冊。返品はマイナスの数量）
  control/dt=YYYY-MM-DD.csv            POS が別に送る「その日の店ごとの件数と合計」（照合に使う）
  master/stores.csv  master/books.csv  店と本の一覧
"""

import argparse
import csv
import datetime as dt
import math
import random
from pathlib import Path

GENRES = ["文芸", "ビジネス", "コミック", "児童書", "実用", "学習参考書", "専門書", "雑誌"]
GENRE_WEIGHT = [18, 10, 25, 9, 12, 8, 5, 13]
PRICE = {"文芸": (1500, 2200), "ビジネス": (1600, 2400), "コミック": (528, 748), "児童書": (1100, 1800),
         "実用": (1200, 1900), "学習参考書": (1000, 1800), "専門書": (2800, 6200), "雑誌": (690, 1200)}
PREFS = ["東京都", "神奈川県", "埼玉県", "千葉県", "大阪府", "愛知県", "福岡県", "宮城県"]
PAYMENTS = ["cash", "card", "qr", "emoney"]
PAY_WEIGHT = [30, 35, 25, 10]
FIELDS = ["sale_id", "sold_at", "store_id", "register_no", "isbn", "genre", "quantity",
          "unit_price", "discount", "amount", "payment", "member_id"]


def isbn13(rng):
    body = "9784" + "".join(str(rng.randint(0, 9)) for _ in range(8))
    s = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(body))
    return body + str((10 - s % 10) % 10)


def masters(rng, n_stores, n_books):
    stores = []
    for i in range(1, n_stores + 1):
        size = rng.choice(["S", "M", "M", "L"])
        stores.append({"store_id": f"S{i:03d}", "name": f"さくら書店 {i}号店", "prefecture": PREFS[(i - 1) % len(PREFS)],
                       "size": size, "registers": {"S": 2, "M": 3, "L": 6}[size]})
    books = []
    for _ in range(n_books):
        g = rng.choices(GENRES, GENRE_WEIGHT)[0]
        lo, hi = PRICE[g]
        books.append({"isbn": isbn13(rng), "genre": g, "list_price": rng.randrange(lo, hi + 1, 11)})
    return stores, books


def lines_for(rng, store, day):
    base = {"S": 160, "M": 330, "L": 700}[store["size"]]
    weekday = [0.85, 0.85, 0.9, 0.9, 1.0, 1.45, 1.35][day.weekday()]
    season = 1 + 0.25 * math.cos((day.timetuple().tm_yday - 15) / 365 * 2 * math.pi)  # 年末年始と春休みに多い
    if day.month == 12 and day.day >= 20:
        season += 0.4
    return max(0, int(rng.gauss(base * weekday * season, base * 0.08)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--start", default="2026-01-01")
    ap.add_argument("--days", type=int, default=356)  # 12月22日まで
    ap.add_argument("--stores", type=int, default=40)
    ap.add_argument("--seed", type=int, default=20261223)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    out = Path(a.out)
    stores, books = masters(rng, a.stores, 4000)
    weights = [rng.paretovariate(1.2) for _ in books]  # 一部の本がよく売れる
    (out / "master").mkdir(parents=True, exist_ok=True)
    with open(out / "master/stores.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["store_id", "name", "prefecture", "size", "registers"])
        w.writeheader()
        w.writerows(stores)
    with open(out / "master/books.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["isbn", "genre", "list_price"])
        w.writeheader()
        w.writerows(books)
    members = [f"M{n:07d}" for n in range(1, 60001)]
    start = dt.date.fromisoformat(a.start)
    total = 0
    for d in range(a.days):
        day = start + dt.timedelta(days=d)
        ddir = out / f"sales/dt={day}"
        ddir.mkdir(parents=True, exist_ok=True)
        control = []
        for st in stores:
            n = lines_for(rng, st, day)
            picks = rng.choices(books, weights, k=n)
            secs = sorted(rng.randint(10 * 3600, 22 * 3600 - 1) for _ in range(n))  # 10時〜22時
            amount_sum = 0
            with open(ddir / f"store={st['store_id']}.csv", "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(FIELDS)
                for k, (b, s) in enumerate(zip(picks, secs)):
                    qty = -1 if rng.random() < 0.012 else (2 if rng.random() < 0.04 else 1)
                    disc = 0 if rng.random() > 0.06 else b["list_price"] // 10 * abs(qty)
                    disc = disc if qty > 0 else 0
                    amount = qty * b["list_price"] - disc
                    amount_sum += amount
                    member = rng.choice(members) if rng.random() < 0.42 else ""
                    t = dt.datetime.combine(day, dt.time()) + dt.timedelta(seconds=s)
                    w.writerow([f"{st['store_id']}-{day:%Y%m%d}-{k + 1:05d}", t.strftime("%Y-%m-%dT%H:%M:%S+09:00"),
                                st["store_id"], rng.randint(1, st["registers"]), b["isbn"], b["genre"], qty,
                                b["list_price"], disc, amount, rng.choices(PAYMENTS, PAY_WEIGHT)[0], member])
            control.append([st["store_id"], n, amount_sum])
            total += n
        (out / "control").mkdir(exist_ok=True)
        with open(out / f"control/dt={day}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["store_id", "lines", "amount"])
            w.writerows(control)
    print(f"{a.days}日分・{len(stores)}店・{total:,}行を {out} に書き出しました")


if __name__ == "__main__":
    main()
