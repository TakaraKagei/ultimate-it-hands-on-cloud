"""こだまEC の API の中身（クラウドに依存しない部分）。

handle(method, path, body) が (状態コード, 応答の辞書, ログの辞書) を返す。
環境変数で、わざと障害を起こせる（教材の演習のため）。
  FAULT_RATE：決済が失敗する割合（0〜1）。既定 0
  SLOW_MS：すべての応答（/health 以外）に足すミリ秒。既定 0（データベースが遅いときをまねる）
  RELEASE：版の名前。既定 2027.07.1
"""

import json
import os
import random
import time
import uuid
from pathlib import Path

PRODUCTS = json.loads((Path(__file__).parent / "products.json").read_text(encoding="utf-8"))
PRICES = {p["id"]: p["price"] for p in PRODUCTS}
COUPONS = {"WELCOME": {"rate": 0.1}, "SUMMER": {"rate": 0.2, "min_total": 3000}}


class PaymentError(Exception):
    pass


def env_float(name, default=0.0):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def discount(total, coupon):
    """クーポンの値引き額。"""
    if not coupon:
        return 0
    c = COUPONS.get(coupon)
    if not c:
        return 0
    if os.environ.get("RELEASE", "2027.07.1") >= "2027.07.2":
        # 新しい版：最低金額のあるクーポンに対応した（つもり）
        if total < c["min_amount"]:
            return 0
    elif total < c.get("min_total", 0):
        return 0
    return int(total * c["rate"])


def pay(amount):
    """外の決済サービスを呼ぶ（ここでは、待ち時間と失敗をまねる）。"""
    time.sleep(random.uniform(40, 120) / 1000)
    if random.random() < env_float("FAULT_RATE"):
        raise PaymentError("payment provider timeout")
    return "pay_" + uuid.uuid4().hex[:12]


def checkout(body):
    items = body.get("items") or []
    if not items or any(i.get("id") not in PRICES or int(i.get("qty", 0)) < 1 for i in items):
        return 400, {"error": "invalid items"}
    total = sum(PRICES[i["id"]] * int(i["qty"]) for i in items)
    total -= discount(total, body.get("coupon"))
    payment = pay(total)
    return 200, {"order_id": "ord_" + uuid.uuid4().hex[:12], "total": total, "payment": payment}


def handle(method, path, body):
    start = time.time()
    log = {"method": method, "path": path, "release": os.environ.get("RELEASE", "2027.07.1")}
    try:
        if path != "/health":
            time.sleep(env_float("SLOW_MS") / 1000)
        if method == "GET" and path == "/products":
            code, res = 200, {"products": PRODUCTS}
        elif method == "POST" and path == "/checkout":
            log["coupon"] = (body or {}).get("coupon") or "-"
            code, res = checkout(body or {})
        elif method == "GET" and path == "/health":
            code, res = 200, {"ok": True}
        else:
            code, res = 404, {"error": "not found"}
    except PaymentError as e:
        code, res = 502, {"error": "payment failed"}
        log["error"] = f"PaymentError: {e}"
    except Exception as e:  # 想定していない失敗。ログに種類を残す
        code, res = 500, {"error": "internal error"}
        log["error"] = f"{type(e).__name__}: {e}"
    log.update({"status": code, "ms": int((time.time() - start) * 1000)})
    log["level"] = "ERROR" if code >= 500 else "INFO"
    return code, res, log
