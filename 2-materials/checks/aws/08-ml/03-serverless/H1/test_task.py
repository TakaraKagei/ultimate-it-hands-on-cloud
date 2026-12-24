"""CA01-ML-003-H1 のチェック内容（サーバーレス推論に出すスクリプトと、測るスクリプト）。"""

import re

from helpers import read


def test_1_承認した版だけを使う():
    s = read("deploy.sh")
    assert "list-model-packages" in s and "Approved" in s, "承認（Approved）した版だけを探そう"
    assert re.search(r"--sort-order\s+Descending", s), "いちばん新しい版を選ぼう"
    assert "ModelPackageName" in s, "モデルは、Model Registry の版（ModelPackageName）から作ろう"


def test_2_サーバーレスの設定():
    s = read("deploy.sh")
    assert "ServerlessConfig" in s, "エンドポイントの設定は ServerlessConfig で"
    assert "MemorySizeInMB" in s and "MaxConcurrency" in s, "メモリの大きさと、同時に動く数の上限を決めよう"
    assert "InstanceType" not in s, "インスタンスを置くリアルタイムのエンドポイントにしない"


def test_3_切り替え():
    s = read("deploy.sh")
    assert "create-endpoint " in s or "create-endpoint\n" in s or re.search(r"create-endpoint\s+--", s), \
        "エンドポイントがなければ作る"
    assert "update-endpoint" in s, "あれば、新しい設定に update-endpoint で切り替える（設定は作ったら変えない）"
    assert "wait endpoint-in-service" in s, "使えるようになるまで待とう"


def test_4_測る():
    s = read("measure.sh")
    assert "sagemaker-runtime invoke-endpoint" in s, "invoke-endpoint で呼ぼう"
    assert "instances" in s and "application/json" in s, '{"instances": [...]} を JSON で送ろう'
    assert re.search(r"time|ms", s), "かかった時間を測って出そう"
