"""こもれび珈琲チェーンの練習用データ（架空）を作る。乱数の種を固定して、毎回同じものを作る。"""
import csv, math, random, sys
from datetime import date, timedelta

random.seed(20261223)
HOL = {  # 日本の祝日（2024〜2026年1月）
 "2024-01-01","2024-01-08","2024-02-11","2024-02-12","2024-02-23","2024-03-20","2024-04-29","2024-05-03","2024-05-04","2024-05-05","2024-05-06",
 "2024-07-15","2024-08-11","2024-08-12","2024-09-16","2024-09-22","2024-09-23","2024-10-14","2024-11-03","2024-11-04","2024-11-23",
 "2025-01-01","2025-01-13","2025-02-11","2025-02-23","2025-02-24","2025-03-20","2025-04-29","2025-05-03","2025-05-04","2025-05-05","2025-05-06",
 "2025-07-21","2025-08-11","2025-09-15","2025-09-23","2025-10-13","2025-11-03","2025-11-23","2025-11-24",
 "2026-01-01","2026-01-12"}
STORES = {  # 店：(立地, 基本の客数の倍率, 開店日)
 "S01": ("駅前", 1.4, date(2024,1,1)),
 "S02": ("オフィス街", 1.2, date(2024,1,1)),
 "S03": ("住宅街", 0.9, date(2024,1,1)),
 "S04": ("大学のそば", 1.0, date(2024,1,1)),
 "S05": ("ショッピングモール", 1.1, date(2025,6,1)),   # 新しい店
}
ITEMS = {"hot": 60, "iced": 35, "food": 30}   # 1日の基本の数
CLOSED = {("S02", date(2024,8,13)+timedelta(d)) for d in range(5)} | {("S04", date(2025,3,3)+timedelta(d)) for d in range(14)}  # お盆休み・改装

def temp(d):
    doy = d.timetuple().tm_yday
    return round(16.5 - 10.5*math.cos(2*math.pi*(doy-20)/365) + random.gauss(0, 2.2), 1)

def rows(start, end):
    d = start
    while d <= end:
        t = temp(d); rain = max(0.0, round(random.expovariate(1/6) - 4, 1)) if random.random() < 0.3 else 0.0
        hol = d.isoformat() in HOL; wd = d.weekday()
        for s, (kind, mult, opened) in STORES.items():
            if d < opened: continue
            if kind == "オフィス街": wk = 0.45 if (wd >= 5 or hol) else 1.0
            elif kind == "大学のそば":
                wk = 0.6 if (wd >= 5 or hol) else 1.0
                if d.month in (2, 3, 8, 9): wk *= 0.55   # 大学の休み
            elif kind in ("駅前",): wk = 0.85 if (wd >= 5 or hol) else 1.0
            else: wk = 1.35 if (wd >= 5 or hol) else 0.9
            if s == "S05": wk *= min(1.0, 0.6 + 0.4*(d - opened).days/90)   # 開店から3か月で慣れる
            if s == "S03" and d >= date(2025,10,1): wk *= 0.78              # 近くに競合店
            if rain > 5: wk *= 0.85
            for it, base in ITEMS.items():
                if (s, d) in CLOSED: q = 0
                else:
                    if it == "hot": tf = max(0.35, 1.6 - 0.045*t)
                    elif it == "iced": tf = max(0.15, -0.35 + 0.06*t)
                    else: tf = 1.0
                    lam = base*mult*wk*tf
                    q = max(0, int(round(random.gauss(lam, math.sqrt(lam)*1.1))))
                yield [d.isoformat(), s, it, q, t, rain, int(hol)]
        d += timedelta(1)

def write(path, start, end):
    with open(path, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date","store_id","item","qty","temp_max","rain_mm","is_holiday"])
        n = 0
        for r in rows(start, end): w.writerow(r); n += 1
    print(path, n)

write(sys.argv[1], date(2024,1,1), date(2025,12,31))
write(sys.argv[2], date(2026,1,1), date(2026,1,31))
