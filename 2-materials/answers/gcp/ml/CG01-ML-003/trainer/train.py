"""需要予測のモデルを学習する（Vertex AI のカスタム学習で動かす）。

1. cutoff の日までで学習し、その後の28日で WAPE を測る（ベースラインとも比べる）
2. 全部のデータで学習し直して、model.joblib を保存する
Cloud Storage は /gcs/バケット名/... として読み書きできる（Cloud Storage FUSE）。
"""

import argparse
import json
import os

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from features import FEATURES, prepare


def fuse(path):
    return path.replace("gs://", "/gcs/", 1) if path.startswith("gs://") else path


def wape(y, p):
    return float(np.abs(y - p).sum() / y.sum() * 100)


def fit(train):
    m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=0)
    m.fit(train[FEATURES], train["qty"])
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--cutoff", default="2025-12-03")
    ap.add_argument("--test-days", type=int, default=28)
    ap.add_argument("--model-dir", default=os.environ.get("AIP_MODEL_DIR", "model"))
    a = ap.parse_args()

    df = prepare(pd.read_csv(fuse(a.data)))
    usable = df.dropna(subset=["qty", "lag_7", "lag_14", "mean_28_before_7"])
    cutoff = pd.Timestamp(a.cutoff)
    end = cutoff + pd.Timedelta(days=a.test_days)
    train = usable[usable.date <= cutoff]
    test = usable[(usable.date > cutoff) & (usable.date <= end)]

    model = fit(train)
    pred = model.predict(test[FEATURES])
    metrics = {
        "train_rows": len(train), "test_rows": len(test),
        "test_period": [str((cutoff + pd.Timedelta(days=1)).date()), str(end.date())],
        "wape_model": round(wape(test.qty, pred), 1),
        "wape_baseline": round(wape(test.qty, test.lag_7), 1),
        "wape_model_by_item": {k: round(wape(g.qty, pred[test.item == k]), 1) for k, g in test.groupby("item")},
    }
    print(json.dumps(metrics, ensure_ascii=False))

    final = fit(usable)  # 本番用：全部のデータで学び直す
    out = fuse(a.model_dir)
    os.makedirs(out, exist_ok=True)
    joblib.dump(final, os.path.join(out, "model.joblib"))
    with open(os.path.join(out, "metrics.json"), "w") as f:
        json.dump(metrics, f, ensure_ascii=False)
    print("saved", a.model_dir)


if __name__ == "__main__":
    main()
