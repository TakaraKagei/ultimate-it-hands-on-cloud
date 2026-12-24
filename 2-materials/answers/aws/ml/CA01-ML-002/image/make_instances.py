"""バッチ予測の入力（JSON Lines）を作る。1行が1日・1店・1商品の特徴量の並び。

使い方：python make_instances.py 過去の売上.csv 予報.csv 出力.jsonl キー.csv
  予報.csv：予測したい日の date・store_id・item・temp_max・rain_mm・is_holiday（qty はなくてよい）
"""

import json
import sys

import pandas as pd

from features import FEATURES, prepare


def main(history, forecast, out_jsonl, out_keys):
    h = pd.read_csv(history)
    f = pd.read_csv(forecast)
    f["qty"] = float("nan")  # まだ分からない
    df = prepare(pd.concat([h, f[h.columns]], ignore_index=True))
    target = df[df.date.isin(pd.to_datetime(f.date.unique()))].copy()
    target = target.dropna(subset=["lag_7", "lag_14", "mean_28_before_7"])
    with open(out_jsonl, "w") as w:
        for row in target[FEATURES].itertuples(index=False):
            w.write(json.dumps([float(v) for v in row]) + "\n")
    target[["date", "store_id", "item"] + FEATURES].to_csv(out_keys, index=False)
    print(len(target), "行")


if __name__ == "__main__":
    main(*sys.argv[1:5])
