"""まとめて予測する（SageMaker の処理ジョブで動かす）。

入力：1行が特徴量の並び（JSON の配列）の JSON Lines
出力：1行が {"instance": [...], "prediction": 数}
"""

import argparse
import glob
import json
import os
import tarfile

import joblib
import pandas as pd

from features import FEATURES


def load_model(path):
    if path.endswith(".tar.gz"):
        with tarfile.open(path) as t:
            t.extractall("/tmp/model", filter="data")
        path = "/tmp/model/model.joblib"
    return joblib.load(path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="/opt/ml/processing/input/model/model.tar.gz")
    ap.add_argument("--input", default="/opt/ml/processing/input/instances")
    ap.add_argument("--output", default="/opt/ml/processing/output/predictions")
    a = ap.parse_args(argv)

    model = load_model(a.model)
    os.makedirs(a.output, exist_ok=True)
    n = 0
    for path in sorted(glob.glob(os.path.join(a.input, "*.jsonl"))):
        rows = [json.loads(line) for line in open(path) if line.strip()]
        preds = model.predict(pd.DataFrame(rows, columns=FEATURES))
        out = os.path.join(a.output, os.path.basename(path) + ".out")
        with open(out, "w") as w:
            for r, p in zip(rows, preds):
                w.write(json.dumps({"instance": r, "prediction": float(p)}) + "\n")
        n += len(rows)
    print("predicted", n)


if __name__ == "__main__":
    main()
