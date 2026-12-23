"""CA01-EVNT-003-H2 のチェック内容（Terraform：まねっこ・記録の表・ステートマシン）。"""

from helpers import TARGET, Terraform


def tf():
    return Terraform(TARGET / "infra")


def test_1_標準のワークフロー():
    t = tf()
    m = t.resource("aws_sfn_state_machine")
    assert m.get("type") == "STANDARD", "お金が動く手順は、1回だけ動き、履歴が残る STANDARD に"
    assert "templatefile" in str(m.get("definition")), \
        "ステートマシンの定義は statemachine.asl.json を templatefile で読み、関数の ARN を埋めよう（書き写さない）"


def test_2_ステートマシンの権限():
    pol = str(tf().data("aws_iam_policy_document").get("sfn"))
    assert "lambda:InvokeFunction" in pol, "ステートマシンには、関数を呼ぶ権限（lambda:InvokeFunction）を"
    assert "\"*\"" not in pol and "'*'" not in pol, "呼べるのは、その関数だけ（* にしない）"


def test_3_まねっこの権限():
    t = tf()
    pol = str(t.data("aws_iam_policy_document").get("services"))
    assert "dynamodb:GetItem" in pol and "dynamodb:PutItem" in pol, "まねっこは、記録の表を読み書きする"
    assert "aws_dynamodb_table" in pol and "\"*\"" not in pol, "読み書きできるのは、その表だけ"
    fn = t.resource("aws_lambda_function")
    assert "CALLS_TABLE" in str(fn.get("environment")), "表の名前は、環境変数 CALLS_TABLE で渡そう"
