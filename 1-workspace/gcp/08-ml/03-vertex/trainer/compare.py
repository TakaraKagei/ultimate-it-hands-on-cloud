"""バッチ予測の結果を、日付・店・商品に戻し、実際の数とベースラインと比べる。

使い方：python compare.py 予測の結果のフォルダ キー.csv 実際.csv
  結果の1行は {"instance": [...], "prediction": 数}。行の順番は、入力と同じとは限らない
"""

import glob
import json
import os
import sys

import pandas as pd

from features import FEATURES

KEY = ["store", "item_code", "day_of_week"]  # 7日分なら、曜日で日付が1つに決まる


def load_predictions(folder):
    rows = []
    for path in glob.glob(os.path.join(folder, "prediction.results-*")):
        with open(path) as f:
            for line in f:
                r = json.loads(line)
                rows.append(dict(zip(FEATURES, r["instance"]), prediction=r["prediction"]))
    return pd.DataFrame(rows)


def wape(y, p):
    return round(float((y - p).abs().sum() / y.sum() * 100), 1)


def main(folder, keys_csv, actual_csv):
    pred = load_predictions(folder)
    keys = pd.read_csv(keys_csv)
    df = keys.merge(pred[KEY + ["prediction"]], on=KEY, how="left")
    assert df["prediction"].notna().all(), "予測のない行がある"
    actual = pd.read_csv(actual_csv)[["date", "store_id", "item", "qty"]]
    df = df.merge(actual, on=["date", "store_id", "item"])
    print(f"{len(df)}行  {df.date.min()}〜{df.date.max()}")
    print("WAPE モデル", wape(df.qty, df.prediction), "／ ベースライン", wape(df.qty, df.lag_7))
    for item, g in df.groupby("item"):
        print(f"  {item}: モデル {wape(g.qty, g.prediction)} ／ ベースライン {wape(g.qty, g.lag_7)}")
    return df


if __name__ == "__main__":
    main(*sys.argv[1:4])
