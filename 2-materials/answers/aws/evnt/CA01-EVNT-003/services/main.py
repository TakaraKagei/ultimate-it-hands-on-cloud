"""フォトブックの注文で呼ぶ「外のサービス」のまねっこ（決済・本の生成・印刷会社・通知）。

最初から用意してあるファイル。自分では書き換えない。
Lambda の関数（handler）として動く。

注文の scenario で、わざと失敗させられる。
  {"payment": "declined"}       決済が断られる（ずっと同じ）
  {"print": "transient:2"}      印刷会社が、はじめの2回だけ一時的に失敗する
  {"print": "rejected"}         印刷会社が入稿を断る（画像の解像度が足りない、など）
同じ冪等キー（idempotency_key）で2回呼ばれたら、1回目の結果をそのまま返す（二重に請求しない）。
"""

import json
import os
import time

ACTIONS = ("reserve_payment", "render_book", "submit_print", "capture_payment", "cancel_payment", "notify")


class VendorTransient(Exception):
    """一時的な失敗。やり直せば通るかもしれない。"""


class VendorRejected(Exception):
    """印刷会社が断った。やり直しても同じ。"""


class PaymentDeclined(Exception):
    """決済が断られた。やり直しても同じ。"""


# ---- 呼ばれた記録（DynamoDB） ----

def _store():
    import boto3
    table = boto3.resource("dynamodb").Table(os.environ["CALLS_TABLE"])

    def get(key):
        return table.get_item(Key={"key": key}).get("Item")

    def put(key, value):
        table.put_item(Item={"key": key, **value})
    return get, put


def call(action, order, idempotency_key):
    if action not in ACTIONS:
        raise ValueError(f"知らない操作：{action}")
    get, put = _store()
    attempts_key = f"{order['order_id']}#{action}#attempts"
    attempts = int((get(attempts_key) or {}).get("n", 0)) + 1
    put(attempts_key, {"n": attempts})

    done = get(f"idem#{idempotency_key}")
    if done:  # 同じ冪等キーの2回目：1回目の結果を返す
        return {**json.loads(done["result"]), "replayed": True}

    scenario = order.get("scenario") or {}
    if action == "reserve_payment" and scenario.get("payment") == "declined":
        raise PaymentDeclined("カードが使えません")
    if action == "submit_print":
        mode = str(scenario.get("print", ""))
        if mode == "rejected":
            raise VendorRejected("画像の解像度が足りません")
        if mode.startswith("transient:") and attempts <= int(mode.split(":")[1]):
            raise VendorTransient(f"印刷会社が混み合っています（{attempts}回目）")
    if action == "render_book":
        time.sleep(2)  # 本の PDF を作るのに時間がかかる

    result = {"action": action, "order_id": order["order_id"], "attempt": attempts,
              "ref": f"{action[:3]}-{order['order_id']}"}
    put(f"idem#{idempotency_key}", {"result": json.dumps(result)})
    return result


def handler(event, context):
    """Lambda の入口。例外の名前（VendorTransient など）が、Step Functions のエラー名になる。"""
    return call(event["action"], event["order"], event["idempotency_key"])
