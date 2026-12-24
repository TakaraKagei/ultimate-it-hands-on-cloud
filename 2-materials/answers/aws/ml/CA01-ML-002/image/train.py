"""需要予測のモデルを学習する（SageMaker の処理ジョブで動かす）。

1. cutoff の日までで学習し、その後の28日で WAPE を測る（ベースラインとも比べる）
2. 全部のデータで学習し直して、model.tar.gz（中に model.joblib）を保存する
処理ジョブでは、S3 の入力が /opt/ml/processing/input/... に置かれ、
/opt/ml/processing/output/... に書いたものが、終わったあと S3 に上がる。
"""

import argparse
import json
import os
import tarfile

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from features import FEATURES, prepare


def wape(y, p):
    return float(np.abs(y - p).sum() / y.sum() * 100)


def fit(train):
    m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, random_state=0)
    m.fit(train[FEATURES], train["qty"])
    return m


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/opt/ml/processing/input/data/sales_daily.csv")
    ap.add_argument("--cutoff", default="2025-12-03")
    ap.add_argument("--test-days", type=int, default=28)
    ap.add_argument("--model-dir", default="/opt/ml/processing/output/model")
    ap.add_argument("--eval-dir", default="/opt/ml/processing/output/evaluation")
    a = ap.parse_args(argv)

    df = prepare(pd.read_csv(a.data))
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
    os.makedirs(a.model_dir, exist_ok=True)
    os.makedirs(a.eval_dir, exist_ok=True)
    tmp = os.path.join(a.model_dir, "model.joblib")
    joblib.dump(final, tmp)
    with tarfile.open(os.path.join(a.model_dir, "model.tar.gz"), "w:gz") as t:
        t.add(tmp, arcname="model.joblib")  # 推論のときは /opt/ml/model/model.joblib になる
    os.remove(tmp)
    with open(os.path.join(a.eval_dir, "evaluation.json"), "w") as f:
        json.dump(metrics, f, ensure_ascii=False)
    print("saved")


if __name__ == "__main__":
    main()
