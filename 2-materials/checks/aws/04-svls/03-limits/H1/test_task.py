"""CA01-SVLS-003-H1 のチェック内容（送り直しの決まり）。"""

import importlib.util

from helpers import TARGET


def load():
    spec = importlib.util.spec_from_file_location("retry_under_test", TARGET / "retry.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Server:
    """決めた順に状態コードを返す、まねっこのサーバー。"""

    def __init__(self, codes):
        self.codes = list(codes)
        self.calls = 0

    def __call__(self):
        self.calls += 1
        return self.codes.pop(0) if self.codes else 201, {}


def run(R, codes, **kw):
    server, waits = Server(codes), []
    now = [0.0]

    def sleep(s):
        waits.append(s)
        now[0] += s

    result = R.send_with_retry(server, sleep=sleep, clock=lambda: now[0], **kw)
    return result, server.calls, waits


def test_1_送り直すのは混雑と通信の失敗だけ():
    R = load()
    for code in (0, 429, 503):
        assert R.should_retry(code), f"{code} は、送り直せば通るかもしれない。送り直そう"
    for code in (200, 201, 400, 401, 404, 409):
        assert not R.should_retry(code), f"{code} は結果が決まっている。送り直しても同じ（409 の定員は、何度送っても定員）"


def test_2_待ち時間は広がりつつばらつく():
    R = load()
    tops = [R.delay(a, rng=lambda: 1.0) for a in range(8)]
    assert tops[1] > tops[0] and tops[2] > tops[1], "失敗が続くほど、待つ時間の上限を広げよう（指数バックオフ）"
    assert max(tops) <= 5, "待つ時間には上限を付けよう（いくらでも長くしない）"
    assert R.delay(3, rng=lambda: 0.0) < tops[3] / 2, \
        "待つ時間は、上限までの範囲でランダムに選ぼう（ジッター）。全員が同じ間隔だと、また同じ瞬間にぶつかる"


def test_3_回数の上限():
    R = load()
    (status, _, n), calls, _ = run(R, [503] * 50)
    assert calls <= 6, f"503 が続いても、送るのは数回まで（いまは {calls} 回）"
    assert status == 503 and n == calls, "あきらめたときは、最後の状態コードと送った回数を返そう"
    (status, _, n), calls, _ = run(R, [503, 503, 201])
    assert status == 201 and calls == 3, "混雑が解けたら、通った結果を返そう"
    (status, _, n), calls, _ = run(R, [409, 201])
    assert status == 409 and calls == 1, "409 は送り直さない"


def test_4_待たせる時間の上限():
    R = load()
    (_, _, _), _, waits = run(R, [503] * 50, max_attempts=50, budget=4.0, rng=lambda: 1.0)
    assert sum(waits) <= 4.0, f"送り直しで待つ時間の合計は、budget（4秒）まで（いまは {sum(waits):.1f} 秒）"
