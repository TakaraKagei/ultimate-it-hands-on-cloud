"""CG01-EVNT-003-H1 のチェック内容（Workflows の定義）。"""

import re

from helpers import load_yaml, read


def wf():
    return load_yaml("workflow.yaml")


def text():
    return read("workflow.yaml")


def test_1_外を呼ぶときのやり直し():
    t = text()
    assert re.search(r"retry:\s*\n\s*predicate:", t), "http.post に retry（predicate・max_retries・backoff）を付けよう"
    assert "http.default_retry_predicate" in t, \
        "やり直すのは 429・502・503・504・つながらないとき（http.default_retry_predicate）。422 や 402 はやり直さない"
    assert re.search(r"max_retries:\s*\d", t) and "multiplier" in t, "回数と、間隔を広げる倍率を決めよう"
    assert re.search(r"type:\s*OIDC", t), "非公開の Cloud Run は、auth: type: OIDC で呼ぶ"


def test_2_冪等キー():
    t = text()
    assert re.search(r"idempotency_key:\s*\$\{order\.order_id", t), \
        "Workflows の実行には、決まった名前がない。冪等キーは注文の ID から作ろう（2回実行されても二重に請求しない）"


def test_3_断られたときと補償():
    t = text()
    assert re.search(r"e\.code\s*==\s*402", t) and "PaymentDeclined" in t, "決済の 402 は、PaymentDeclined として終える"
    m = re.search(r"except:(.*?)(?=\n    - \w+:\n|\Z)", t[t.find("submit_print"):], re.S)
    assert m and "cancel_payment" in m.group(1), "入稿の失敗（except）で、与信を取り消そう（cancel_payment）"
    assert "PrintFailed" in m.group(1) and "raise" in m.group(1), "取り消した後は raise で、失敗として終える"
    assert "service" in wf() and "main" in wf(), "外を呼ぶ部分は、サブワークフロー（service）にまとめよう"
