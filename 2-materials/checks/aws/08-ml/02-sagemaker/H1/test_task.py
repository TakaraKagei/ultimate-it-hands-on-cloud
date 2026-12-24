"""CA01-ML-002-H1 のチェック内容（学習のコード・イメージ・動かすスクリプト）。

クラウドにはつながず、書き方を読み取って確かめる（手元に scikit-learn がなくてもよい）。
"""

import ast
import re

from helpers import read


def test_1_処理ジョブの場所で読み書きする():
    t = read("image/train.py")
    assert "/opt/ml/processing/input" in t, "入力は /opt/ml/processing/input/... から読む"
    assert "/opt/ml/processing/output" in t, "出力は /opt/ml/processing/output/... に書く（終わったあと S3 に上がる）"
    tree = ast.parse(t)
    mains = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "main"]
    assert mains and mains[0].args.args, "main(argv) のように、引数を受け取れるようにしよう（main.py から呼ぶ）"


def test_2_評価してから全部で学び直す():
    t = read("image/train.py")
    assert "2025-12-03" in t, "cutoff の既定は 2025-12-03（01と同じ分け方）"
    assert "lag_7" in t and "wape_baseline" in t, "ベースライン（lag_7）の WAPE も、同じ行で出そう"
    assert len(re.findall(r"\bfit\(", t)) >= 2 or t.count("fit(") >= 3, \
        "評価用（cutoff まで）と本番用（全部）の、2回学習しよう"
    assert "evaluation.json" in t, "評価の結果を evaluation.json に書こう（Model Registry に付ける）"


def test_3_モデルの包み方():
    t = read("image/train.py")
    assert "model.tar.gz" in t and "tarfile" in t, "model.tar.gz にまとめよう（SageMaker の推論はこの形を読む）"
    assert re.search(r"arcname\s*=\s*['\"]model\.joblib['\"]", t), \
        "tar の一番上に model.joblib を入れよう（推論のとき /opt/ml/model/model.joblib になる）"


def test_4_イメージ():
    d = read("image/Dockerfile")
    assert re.search(r"^FROM\s+python:3\.\d+-slim", d, re.M), "python:3.x-slim のように、版を決めて作ろう"
    assert re.search(r'ENTRYPOINT\s*\[\s*"python"\s*,\s*"main\.py"\s*\]', d), 'ENTRYPOINT ["python", "main.py"]'
    assert not re.search(r"^USER\s", d, re.M), "処理ジョブの出力は root の持ち物。USER にすると書けない"
    reqs = [x.strip() for x in read("image/requirements.txt").splitlines() if x.strip() and not x.startswith("#")]
    names = {re.split(r"[=<>~!]", x)[0].lower() for x in reqs}
    assert {"scikit-learn", "numpy", "joblib", "pandas"} <= names, "4つのライブラリを書こう"
    assert all("==" in x for x in reqs), "すべて == で版を固定しよう（モデルを読むときの版のずれを防ぐ）"


def test_5_上限とイメージの作り方():
    s = read("run.sh")
    assert "service-quotas" in s and "processing job usage" in s, "最初に、処理ジョブの上限を確かめよう"
    assert "--platform linux/amd64" in s, "Mac（arm64）でも、SageMaker で動く linux/amd64 で作ろう"
    assert "oci-mediatypes=false" in s, "推論（03）は OCI 形式を受け付けない。Docker 形式で上げよう"
    assert "IMMUTABLE" in s and "scanOnPush=true" in s, "ECR は、タグの上書き禁止とプッシュ時のスキャン"
    assert "put-public-access-block" in s, "バケットの公開を、すべて止めよう"


def test_6_ロールをしぼる():
    s = read("run.sh")
    assert "sagemaker.amazonaws.com" in s and "aws:SourceAccount" in s, \
        "信頼するのは SageMaker で、自分のアカウントからだけ（aws:SourceAccount）"
    assert "arn:aws:s3:::$B/*" in s or "arn:aws:s3:::${B}/*" in s, "S3 の権限は、このバケットの中だけ"
    assert not re.search(r'"s3:\*"', s) and "AmazonS3FullAccess" not in s, "S3 のすべての権限は渡さない"
    assert "AmazonSageMakerFullAccess" not in s, "広い管理ポリシーは使わない"


def test_7_ジョブと登録():
    s = read("run.sh")
    assert s.count("create-processing-job") >= 1 and "ml.t3.medium" in s, "処理ジョブ（ml.t3.medium）で動かそう"
    assert "train" in s and "predict" in s, "学習と予測の、2つの処理ジョブ"
    assert "wait processing-job-completed-or-stopped" in s, "終わるまで待ってから、次へ進もう"
    assert "create-model-package" in s and "PendingManualApproval" in s, "登録は承認待ちで"
    assert "--model-metrics" in s and "evaluation.json" in s, "評価の結果を、版と一緒に記録しよう"
