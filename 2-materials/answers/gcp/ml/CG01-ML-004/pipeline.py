"""学び直しのパイプライン（Vertex AI Pipelines）：学習 → 評価 → 合格なら Model Registry に新しい版を登録。

使い方：python pipeline.py IMAGE   → pipeline.yaml を書き出す（コンパイル）
"""

import sys
from typing import NamedTuple

from kfp import compiler, dsl

IMAGE = sys.argv[1] if len(sys.argv) > 1 else "TRAINER_IMAGE"
SERVE = "asia-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-6:latest"


@dsl.container_component
def train(data: str, cutoff: str, model: dsl.Output[dsl.Model]):
    """03 と同じ学習のイメージ。モデルと metrics.json を、パイプラインが用意した場所に書く。"""
    return dsl.ContainerSpec(
        image=IMAGE,
        command=["python", "/app/train.py"],
        args=["--data", data, "--cutoff", cutoff, "--model-dir", model.path],
    )


@dsl.component(base_image="python:3.10-slim")
def evaluate(model: dsl.Input[dsl.Model], max_wape: float) -> NamedTuple(
        "Result", [("passed", str), ("wape_model", float), ("wape_baseline", float)]):
    """metrics.json を読み、合格の線（max_wape 以下、かつベースラインより小さい）を判定する。"""
    import json
    import os
    m = json.load(open(os.path.join(model.path, "metrics.json")))
    passed = m["wape_model"] <= max_wape and m["wape_model"] < m["wape_baseline"]
    print(m)
    return ("true" if passed else "false", m["wape_model"], m["wape_baseline"])


@dsl.component(base_image="python:3.10-slim", packages_to_install=["google-cloud-aiplatform==2.13.0"])
def register(model: dsl.Input[dsl.Model], project: str, location: str, display_name: str,
             wape_model: float) -> str:
    """同じ名前のモデルがあれば、その新しい版として登録する。"""
    from google.cloud import aiplatform
    aiplatform.init(project=project, location=location)
    found = aiplatform.Model.list(filter=f'display_name="{display_name}"')
    uploaded = aiplatform.Model.upload(
        display_name=display_name,
        artifact_uri=model.uri,
        serving_container_image_uri="asia-docker.pkg.dev/vertex-ai/prediction/sklearn-cpu.1-6:latest",
        parent_model=found[0].resource_name if found else None,
        is_default_version=False,       # 本番の版は、人が確かめてから切り替える
        version_aliases=["pending-review"],
        version_description=f"retrain pipeline, WAPE {wape_model}",
        labels={"project": "uitho-cloud", "lesson": "08-ml"},
    )
    return uploaded.versioned_resource_name


@dsl.container_component
def too_weak(message: str):
    """合格しなかったら、理由を出して失敗にする（気づけるように）。"""
    return dsl.ContainerSpec(image="python:3.10-slim", command=["sh", "-c", 'echo "$0"; exit 1'], args=[message])


@dsl.pipeline(name="uitho-komorebi-retrain")
def retrain(project: str, data: str, cutoff: str = "2026-01-03", max_wape: float = 16.8,
            location: str = "asia-northeast1", display_name: str = "uitho-komorebi-demand"):
    t = train(data=data, cutoff=cutoff).set_cpu_limit("4").set_memory_limit("16G")
    e = evaluate(model=t.outputs["model"], max_wape=max_wape)
    with dsl.If(e.outputs["passed"] == "true", name="passed"):
        register(model=t.outputs["model"], project=project, location=location,
                 display_name=display_name, wape_model=e.outputs["wape_model"])
    with dsl.Else(name="failed"):
        too_weak(message="合格の線に届かないので登録しない")


if __name__ == "__main__":
    compiler.Compiler().compile(retrain, "pipeline.yaml")
    print("pipeline.yaml")
