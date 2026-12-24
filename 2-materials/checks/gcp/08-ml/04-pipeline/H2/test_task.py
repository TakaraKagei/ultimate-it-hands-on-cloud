"""CG01-ML-004-H2 のチェック内容（Vertex AI Pipelines の定義と、動かすスクリプト）。

kfp がなくても確かめられるように、pipeline.py を読み取って確かめる。
"""

import ast
import re

from helpers import read


def tree():
    try:
        return ast.parse(read("pipeline.py"))
    except SyntaxError as e:
        raise AssertionError(f"pipeline.py の {e.lineno}行目に、書き方の誤りがあります") from None


def decorated(name):
    """デコレータ name（例：dsl.component）の付いた関数の名前。"""
    out = []
    for f in tree().body:
        if isinstance(f, ast.FunctionDef):
            for d in f.decorator_list:
                if name in ast.unparse(d):
                    out.append(f.name)
    return out


def test_1_部品():
    s = read("pipeline.py")
    assert decorated("dsl.container_component"), "学習は、03のイメージを使う container_component で"
    assert "dsl.Output[dsl.Model]" in s, "学習の出力は、モデルの成果物（Output[Model]）にする"
    assert "/app/train.py" in s or "train.py" in s, "03と同じ train.py を動かす"
    assert len(decorated("dsl.component")) >= 2, "評価と登録を、Python の部品で書こう"


def test_2_評価で判定する():
    s = read("pipeline.py")
    assert "metrics.json" in s, "学習が書いた metrics.json を読もう"
    assert "wape_baseline" in s and "max_wape" in s, "合格の線（max_wape）と、ベースラインの両方と比べる"


def test_3_合格したときだけ登録():
    s = read("pipeline.py")
    assert "dsl.If(" in s and ("dsl.Else(" in s), "合格なら登録、届かなければ失敗にする（dsl.If と dsl.Else）"
    assert "parent_model" in s, "同じモデルの新しい版として登録しよう"
    assert re.search(r"is_default_version\s*=\s*False", s), "本番の版（既定の版）は、人が確かめてから切り替える"
    assert "exit 1" in s or "sys.exit" in s or "raise" in s, "届かなければ、失敗で終わらせよう（気づけるように）"


def test_4_版を固定する():
    s = read("pipeline.py")
    for m in re.finditer(r"packages_to_install\s*=\s*\[([^\]]*)\]", s):
        for pkg in re.findall(r"['\"]([^'\"]+)['\"]", m.group(1)):
            assert "==" in pkg, f"{pkg}：部品の中で入れるパッケージも、== で版を固定しよう"
    assert "@dsl.pipeline" in s, "@dsl.pipeline でパイプラインを定義しよう"


def test_5_専用のサービスアカウント():
    s = read("run.sh")
    assert "service-accounts create" in s and "serviceAccount" in s, "パイプライン専用のサービスアカウントで動かそう"
    assert "roles/editor" not in s and "roles/owner" not in s, "広すぎる役割は付けない"
    assert "roles/aiplatform.user" in s, "Vertex AI を使う役割"
    assert "buckets add-iam-policy-binding" in s, "バケットの権限は、このバケットだけに付けよう"


def test_6_動かす():
    s = read("run.sh")
    assert "pipelineJobs" in s, "パイプラインのジョブを REST で作ろう"
    assert "2026-01-03" in s, "cutoff を 2026-01-03 にして動かそう"
    assert re.search(r"tail -n \+2", s), "1月の実際の数を足すとき、見出しの行は1回だけに"
    assert "PIPELINE_STATE_FAILED" in s, "終わるまで待ち、結果を出そう"
