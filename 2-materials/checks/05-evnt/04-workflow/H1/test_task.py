"""C01-EVNT-004-H1 のチェック内容（Step Functions のステートマシン）。"""

import json

from helpers import TARGET, Terraform, read

PERMANENT = {"VendorRejected", "PaymentDeclined"}


def sm():
    try:
        return json.loads(read("statemachine.asl.json"))
    except json.JSONDecodeError as e:
        raise AssertionError(f"statemachine.asl.json を JSON として読めません：{e}") from None


def states():
    return sm().get("States") or {}


def tasks():
    return {k: v for k, v in states().items() if v.get("Type") == "Task"}


def chain():
    s, name, seen = states(), sm().get("StartAt"), []
    while name and name not in seen:
        seen.append(name)
        name = s[name].get("Next")
    return seen


def test_1_手順の順番():
    path = chain()
    order = ["reserve_payment", "render_book", "submit_print", "capture_payment", "notify"]
    actions = [states()[n].get("Parameters", {}).get("Payload", {}).get("action") for n in path]
    assert actions == order, f"成功したときの順番は {' → '.join(order)}（いまは {actions}）"


def test_2_一時的な失敗だけをやり直す():
    for name, t in tasks().items():
        assert t.get("TimeoutSeconds"), f"{name} に TimeoutSeconds を付けよう（相手が返事をしないと、ずっと待つ）"
        retry = t.get("Retry") or []
        transient = [r for r in retry if "VendorTransient" in r.get("ErrorEquals", [])]
        assert transient, f"{name} の Retry に VendorTransient を"
        r = transient[0]
        assert r.get("MaxAttempts", 3) >= 2 and r.get("BackoffRate", 2) > 1, f"{name}：回数（MaxAttempts）と、間隔を広げる倍率（BackoffRate）"
        assert r.get("JitterStrategy") == "FULL", f"{name}：JitterStrategy を FULL にして、送り直しをばらつかせよう"
        for rr in retry:
            bad = set(rr.get("ErrorEquals", [])) & (PERMANENT | {"States.ALL"})
            assert not bad, f"{name}：{bad} はやり直しても同じ。Retry に入れない"


def test_3_断られたら補償する():
    s = states()
    first = s[sm()["StartAt"]]
    catch = {e for c in first.get("Catch", []) for e in c.get("ErrorEquals", [])}
    nxt = [c.get("Next") for c in first.get("Catch", []) if "PaymentDeclined" in c.get("ErrorEquals", [])]
    assert "PaymentDeclined" in catch and nxt and s[nxt[0]].get("Type") == "Fail", \
        "決済が断られたら、何もせずに失敗で終える（まだ何も確保していない）"
    submit = next(v for v in s.values() if v.get("Parameters", {}).get("Payload", {}).get("action") == "submit_print")
    targets = [c.get("Next") for c in submit.get("Catch", [])]
    assert targets, "入稿の失敗を Catch しよう"
    comp = s[targets[0]]
    assert comp.get("Parameters", {}).get("Payload", {}).get("action") == "cancel_payment", \
        "入稿できなかったら、与信を取り消す（cancel_payment）。お金だけ押さえたままにしない"
    assert comp.get("Retry"), "取り消しは、必ず成功させたい。Retry を付けよう"
    assert s[comp.get("Next")].get("Type") == "Fail", "取り消した後は、失敗として終える（成功に見せない）"


def test_4_冪等キーと権限():
    for name, t in tasks().items():
        key = str(t.get("Parameters", {}).get("Payload", {}).get("idempotency_key.$", ""))
        assert "$$.Execution.Name" in key, \
            f"{name}：冪等キーに実行の名前（$$.Execution.Name）を入れよう。注文の ID を実行の名前にすると、二度押しでも1つ"
    t = Terraform(TARGET / "infra")
    m = t.resource("aws_sfn_state_machine")
    assert m.get("type") == "STANDARD", "お金が動く手順は、1回だけ動く STANDARD に"
    pol = str(t.data("aws_iam_policy_document").get("sfn"))
    assert "lambda:InvokeFunction" in pol and "\"*\"" not in pol and "'*'" not in pol, "ステートマシンは、その関数を呼ぶ権限だけ"
