"""特徴量を作る。学習（train.py）と予測の入力（make_instances.py）で、同じ関数を使う。"""

import pandas as pd

STORES = {"S01": 0, "S02": 1, "S03": 2, "S04": 3, "S05": 4}
ITEMS = {"hot": 0, "iced": 1, "food": 2}
# 予測のときに、この順で値を並べて渡す（順番を変えると、予測がでたらめになる）
FEATURES = ["lag_7", "lag_14", "mean_28_before_7", "day_of_week", "month",
            "temp_max", "rain_mm", "is_holiday", "store", "item_code"]


def open_days(df):
    """休みの日（その店の全商品が0）を除く。"""
    total = df.groupby(["date", "store_id"])["qty"].transform("sum")
    return df[total > 0].copy()


def add_features(df):
    """7日前より古い数だけを使う（7日先まで予測するため。前の日の数は使わない）。"""
    df = df.sort_values(["store_id", "item", "date"]).copy()
    g = df.groupby(["store_id", "item"])["qty"]
    df["lag_7"] = g.shift(7)
    df["lag_14"] = g.shift(14)
    df["mean_28_before_7"] = g.transform(lambda s: s.shift(7).rolling(28, min_periods=14).mean())
    df["day_of_week"] = df["date"].dt.weekday
    df["month"] = df["date"].dt.month
    df["store"] = df["store_id"].map(STORES)
    df["item_code"] = df["item"].map(ITEMS)
    return df


def prepare(df):
    """日付を連続させてから特徴量を作る（休みの日は qty を欠けた値にして、平均に入れない）。"""
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    total = df.groupby(["date", "store_id"])["qty"].transform("sum")
    df.loc[total == 0, "qty"] = float("nan")
    return add_features(df)
