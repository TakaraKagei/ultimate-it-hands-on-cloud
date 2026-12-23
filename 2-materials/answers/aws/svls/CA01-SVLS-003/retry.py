"""申し込みの画面（ブラウザのコード）が使う、送り直しの決まりを Python で書いたもの。

send() は、1回送って (状態コード, 本文) を返す関数。通信に失敗したときは状態コード 0 を返す。
"""

import random
import time

# 送り直してよい：混雑（503・429）、手前の中継の失敗（502・504）、通信の失敗（0）
RETRYABLE = frozenset({0, 429, 502, 503, 504})


def should_retry(status):
    """結果が決まった応答（2xx、400・401・404・409 など）は送り直さない。"""
    return status in RETRYABLE


def delay(attempt, base=0.2, cap=3.0, rng=random.random):
    """attempt 回目（0から）の失敗の後に待つ秒数。

    上限を 2 倍ずつ広げ（指数バックオフ）、その範囲でランダムに選ぶ（フルジッター）。
    みんなが同じ間隔で送り直すと、同じ瞬間にまたぶつかるため。
    """
    return rng() * min(cap, base * 2 ** attempt)


def send_with_retry(send, max_attempts=5, budget=10.0, sleep=time.sleep, clock=time.monotonic, rng=random.random):
    """送り直しの回数と、全体の待ち時間に上限を付けて送る。

    戻り値：(最後の状態コード, 本文, 送った回数)
    """
    started = clock()
    for attempt in range(max_attempts):
        status, body = send()
        if not should_retry(status) or attempt == max_attempts - 1:
            return status, body, attempt + 1
        wait = delay(attempt, rng=rng)
        if clock() - started + wait > budget:
            return status, body, attempt + 1
        sleep(wait)
    raise AssertionError("ここには来ない")
