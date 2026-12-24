"""CG01-ML-003-H1 のチェック内容（学習のコード・イメージ・動かすスクリプト）。

クラウドにはつながず、書き方を読み取って確かめる（手元に scikit-learn がなくてもよい）。
"""

import re

from helpers import read


def test_1_Cloud_Storageの読み書き():
    t = read("trainer/train.py")
    assert "AIP_MODEL_DIR" in t, "--model-dir の既定は、環境変数 AIP_MODEL_DIR"
    assert "/gcs/" in t and "gs://" in t, "gs:// を /gcs/ に読み替えよう（Cloud Storage FUSE）"


def test_2_評価してから全部で学び直す():
    t = read("trainer/train.py")
    assert "2025-12-03" in t, "cutoff の既定は 2025-12-03（01と同じ分け方）"
    assert "lag_7" in t and "wape_baseline" in t, "ベースライン（lag_7）の WAPE も、同じ行で出そう"
    assert t.count("fit(") >= 3, "評価用（cutoff まで）と本番用（全部）の、2回学習しよう"
    assert "model.joblib" in t, "予測用のコンテナが読むのは model.joblib"
    assert "metrics.json" in t, "評価の結果を metrics.json に残そう"


def test_3_予測用のコンテナと版をそろえる():
    reqs = {}
    for line in read("trainer/requirements.txt").splitlines():
        line = line.split("#")[0].strip()
        if line:
            assert "==" in line, f"{line}：== で版を固定しよう"
            k, v = line.split("==")
            reqs[k.strip().lower()] = v.strip()
    assert reqs.get("numpy", "").startswith("1."), \
        "予測用のコンテナ（sklearn-cpu.1-6）の NumPy は 1.26.4。NumPy 2 で保存すると読めない"
    assert reqs.get("scikit-learn", "").startswith("1.6"), "scikit-learn は予測用のコンテナと同じ 1.6 系"
    assert "joblib" in reqs and "pandas" in reqs, "joblib と pandas も固定しよう"
    d = read("trainer/Dockerfile")
    assert re.search(r"^FROM\s+python:3\.10", d, re.M), "予測用のコンテナと同じ Python 3.10"
    assert re.search(r"^USER\s+\S+", d, re.M), "一般ユーザーで動かそう"
    assert "train.py" in d and "ENTRYPOINT" in d, "ENTRYPOINT で train.py を動かす"


def test_4_置き場所():
    s = read("run.sh")
    assert "--public-access-prevention" in s and "--uniform-bucket-level-access" in s, "バケットは公開を止める"
    assert "--immutable-tags" in s, "Artifact Registry は、タグの上書きを禁止しよう"
    assert "builds submit" in s, "Cloud Build で linux/amd64 のイメージを作ろう"


def test_5_学習と登録():
    s = read("run.sh")
    assert "custom-jobs create" in s, "カスタム学習ジョブで学習しよう"
    assert re.search(r"JOB_STATE_FAILED", s), "学習が失敗したら、先へ進まずに止めよう"
    assert "models upload" in s and "sklearn-cpu.1-6:latest" in s, "予測用のコンテナ（:latest まで）を指定して登録しよう"
    assert "--parent-model" in s and "projects/" in s and "/models/" in s, \
        "2回目からは --parent-model（完全な名前）で、同じモデルの新しい版にしよう"


def test_6_バッチ予測():
    s = read("run.sh")
    assert "make_instances.py" in s and "forecast_0101.csv" in s, "1月1日〜7日の入力を、学習と同じ features.py で作ろう"
    assert "batchPredictionJobs" in s, "バッチ予測は REST API で作る（gcloud にはない）"
    assert "e2-standard-2" in s and "startingReplicaCount" in s, "予測の機械は小さく、1台で"
    assert "endpoints create" not in s and "deploy-model" not in s, "毎朝1回の予測なら、エンドポイントは作らない"
    assert "compare.py" in s, "結果を、1月の実際の数と比べよう"
