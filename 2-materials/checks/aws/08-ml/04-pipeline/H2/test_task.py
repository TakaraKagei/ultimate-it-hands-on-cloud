"""CA01-ML-004-H2 のチェック内容（SageMaker Pipelines の定義と、動かすスクリプト）。"""

import json
import re

from helpers import read


def p():
    try:
        return json.loads(read("pipeline.json"))
    except json.JSONDecodeError as e:
        raise AssertionError(f"pipeline.json が JSON として読めません：{e}") from None


def steps(d):
    out = {}
    for s in d.get("Steps", []):
        out[s["Name"]] = s
        if s.get("Type") == "Condition":
            for t in s["Arguments"].get("IfSteps", []) + s["Arguments"].get("ElseSteps", []):
                out[t["Name"]] = t
    return out


def test_1_パラメータ():
    d = p()
    assert d.get("Version") == "2020-12-01", "Version は 2020-12-01"
    names = {x["Name"]: x for x in d.get("Parameters", [])}
    for n in ("DataUri", "Cutoff", "MaxWape"):
        assert n in names, f"パラメータ {n} を作ろう（値を決め打ちにしない）"
    assert names["MaxWape"].get("Type") == "Float", "MaxWape は数（Float）"


def test_2_学習のステップ():
    s = steps(p())
    t = next((x for x in s.values() if x.get("Type") == "Processing"), None)
    assert t, "Processing のステップで学習しよう"
    text = json.dumps(t)
    assert "Parameters.Cutoff" in text and "Parameters.DataUri" in text, "パラメータを使おう"
    assert "Execution.PipelineExecutionId" in text, "出力の場所に実行のIDを入れて、前の結果を上書きしない"
    pf = t.get("PropertyFiles") or []
    assert pf and pf[0].get("FilePath") == "evaluation.json", "evaluation.json をプロパティファイルにしよう"
    outs = [o["OutputName"] for o in t["Arguments"]["ProcessingOutputConfig"]["Outputs"]]
    assert pf[0].get("OutputName") in outs, "プロパティファイルの OutputName は、処理ジョブの出力の名前と同じに"


def test_3_合格の判定():
    s = steps(p())
    c = next((x for x in s.values() if x.get("Type") == "Condition"), None)
    assert c, "Condition のステップで、合格かを判定しよう"
    text = json.dumps(c["Arguments"]["Conditions"])
    assert "Std:JsonGet" in text and "wape_model" in text, "evaluation.json の wape_model を読もう"
    assert "Parameters.MaxWape" in text, "合格の線はパラメータ MaxWape と比べる"
    assert "wape_baseline" in text, "ベースラインより小さいことも条件に"


def test_4_登録と失敗():
    s = steps(p())
    c = next(x for x in s.values() if x.get("Type") == "Condition")
    ifs = [x["Type"] for x in c["Arguments"].get("IfSteps", [])]
    els = [x["Type"] for x in c["Arguments"].get("ElseSteps", [])]
    assert "RegisterModel" in ifs, "合格なら RegisterModel で登録"
    assert "Fail" in els, "届かなければ Fail で失敗にする（気づけるように）"
    reg = next(x for x in c["Arguments"]["IfSteps"] if x["Type"] == "RegisterModel")
    assert reg["Arguments"].get("ModelApprovalStatus") == "PendingManualApproval", "登録は承認待ちで"
    assert "model.tar.gz" in json.dumps(reg), "モデルの場所は、学習の出力に model.tar.gz をつなげたもの"


def test_5_個人の情報を書かない():
    text = read("pipeline.json")
    assert not re.search(r"\d{12}", text), "アカウントIDを書かない（ROLE_ARN などを run.sh で置き換える）"


def test_6_動かすスクリプト():
    s = read("run.sh")
    assert "iam:PassRole" in s and "iam:PassedToService" in s, "ロール自身を渡す権限（渡す先は SageMaker だけ）"
    assert "CreateModelPackageGroup" in s, "登録のステップは CreateModelPackageGroup も呼ぶ"
    assert "update-pipeline" in s and "create-pipeline" in s, "なければ作る、あれば定義を更新する"
    assert "start-pipeline-execution" in s and "2026-01-03" in s, "Cutoff を 2026-01-03 にして動かそう"
    assert re.search(r"tail -n \+2", s), "1月の実際の数を足すとき、見出しの行は1回だけに"
