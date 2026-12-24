"""予測の記録と実際の数を比べ、モデルを見張る（標準ライブラリだけで動く）。

使い方：python monitor.py 予測の記録.csv 実際.csv [始まりの日]
  予測の記録：date・store_id・item・prediction・baseline（その日に出した数と、先週の同じ曜日の数）
  実際：date・store_id・item・qty

見張ること（01で決めた学び直しの条件に、店ごとの偏りを足す）
  1. 週ごとに、モデルの WAPE がベースラインより悪くなっていないか
  2. 店ごとの偏り（予測の合計 ÷ 実際の合計 − 1）が、同じ向きに ±5% を超えて2週続いていないか
     WAPE が良くても、いつも多めに出す店は、毎日捨てる量が増える
週は「始まりの日」から7日ずつ。7日そろわない最後の週は、判断に使わない。
"""

import csv
import json
import sys
from collections import defaultdict
from datetime import date

BIAS_LIMIT = 5.0     # %
BIAS_WEEKS = 2       # 何週続いたら知らせるか


def wape(actual, predicted):
    """誤差の絶対値の合計 ÷ 実際の合計 × 100。実際の合計が0なら None。"""
    total = sum(actual)
    if total == 0:
        return None
    return round(sum(abs(a - p) for a, p in zip(actual, predicted)) / total * 100, 1)


def bias(actual, predicted):
    """予測の合計が、実際の合計より何%多いか（マイナスなら少ない）。"""
    total = sum(actual)
    return None if total == 0 else round((sum(predicted) - total) / total * 100, 1)


def join(predictions_csv, actual_csv):
    """予測の記録と実際の数を、日付・店・商品でつなぐ。休みの日（実際が0の店の日）は除く。"""
    actual = {}
    with open(actual_csv, newline="") as f:
        for r in csv.DictReader(f):
            actual[(r["date"], r["store_id"], r["item"])] = float(r["qty"])
    closed = defaultdict(float)
    for (d, s, _), q in actual.items():
        closed[(d, s)] += q
    rows = []
    with open(predictions_csv, newline="") as f:
        for r in csv.DictReader(f):
            key = (r["date"], r["store_id"], r["item"])
            if key not in actual or closed[(r["date"], r["store_id"])] == 0:
                continue
            rows.append({"date": r["date"], "store": r["store_id"], "item": r["item"],
                         "pred": float(r["prediction"]), "base": float(r["baseline"]), "qty": actual[key]})
    return rows


def weeks(rows, start):
    """始まりの日から7日ずつに分ける。7日そろった週だけを返す。"""
    s = date.fromisoformat(start)
    out = defaultdict(list)
    for r in rows:
        out[(date.fromisoformat(r["date"]) - s).days // 7 + 1].append(r)
    return {w: rs for w, rs in sorted(out.items()) if w >= 1 and len({r["date"] for r in rs}) == 7}


def report(predictions_csv, actual_csv, start):
    result = {"weeks": [], "alerts": []}
    by_store = defaultdict(list)          # 店 → 週ごとの偏り
    for w, rs in weeks(join(predictions_csv, actual_csv), start).items():
        q = [r["qty"] for r in rs]
        entry = {"week": w, "from": min(r["date"] for r in rs), "to": max(r["date"] for r in rs),
                 "wape_model": wape(q, [r["pred"] for r in rs]),
                 "wape_baseline": wape(q, [r["base"] for r in rs]), "bias_by_store": {}}
        if entry["wape_model"] > entry["wape_baseline"]:
            result["alerts"].append({"kind": "worse_than_baseline", "week": w,
                                     "wape_model": entry["wape_model"], "wape_baseline": entry["wape_baseline"]})
        for store in sorted({r["store"] for r in rs}):
            g = [r for r in rs if r["store"] == store]
            b = bias([r["qty"] for r in g], [r["pred"] for r in g])
            entry["bias_by_store"][store] = b
            by_store[store].append((w, b))
        result["weeks"].append(entry)
    for store, seq in by_store.items():
        for i in range(len(seq) - BIAS_WEEKS + 1):
            win = seq[i:i + BIAS_WEEKS]
            if all(b > BIAS_LIMIT for _, b in win) or all(b < -BIAS_LIMIT for _, b in win):
                result["alerts"].append({"kind": "store_bias", "store": store,
                                         "weeks": [w for w, _ in win], "bias": [b for _, b in win]})
                break                     # 店ごとに、最初に見つかった1回だけ知らせる
    result["retrain"] = bool(result["alerts"])
    return result


if __name__ == "__main__":
    args = sys.argv[1:]
    print(json.dumps(report(args[0], args[1], args[2] if len(args) > 2 else "2026-01-01"),
                     ensure_ascii=False, indent=2))
