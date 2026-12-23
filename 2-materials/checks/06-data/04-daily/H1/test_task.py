"""C01-DATA-004-H1 のチェック内容（集計の前の確かめと、やり直せる集計）。"""

import datetime as dt
import importlib
import re
import sys

from helpers import TARGET, read

JOB = TARGET / "job"


def load(name):
    if str(JOB) not in sys.path:
        sys.path.insert(0, str(JOB))
    for m in ("checks", "engines", "main"):
        sys.modules.pop(m, None)
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as e:
        raise AssertionError(f"job/{name}.py を読み込めません：{e}") from None


CONTROL = "store_id,lines,amount\nS001,3,3000\nS002,2,1500\n"


def row(store, lines, amount, **kw):
    return {"store_id": store, "lines": lines, "amount": amount, "bad_amount": 0, "ids": lines, "bad_date": 0, **kw}


GOOD = [row("S001", 3, 3000), row("S002", 2, 1500)]
STORES = {"S001", "S002"}


def test_1_問題がないときは空():
    c = load("checks")
    control = c.parse_control(CONTROL)
    assert control[0] == {"store_id": "S001", "lines": 3, "amount": 3000}, "parse_control は、件数と合計を数（int）にして返す"
    assert c.compare(GOOD, control, STORES) == [], "問題がなければ、空のリストを返す"


def test_2_見つける問題():
    c = load("checks")
    control = c.parse_control(CONTROL)
    cases = {
        "届いていない店": ([GOOD[0]], control, STORES),
        "POS の合計と合わない": ([row("S001", 3, 2900), GOOD[1]], control, STORES),
        "件数が合わない": ([row("S001", 4, 3000, ids=4), GOOD[1]], control, STORES),
        "同じ sale_id": ([row("S001", 3, 3000, ids=2), GOOD[1]], control, STORES),
        "金額の式が合わない": ([row("S001", 3, 3000, bad_amount=1), GOOD[1]], control, STORES),
        "違う日の売上": ([row("S001", 3, 3000, bad_date=2), GOOD[1]], control, STORES),
        "照合用の件数がない店": (GOOD, c.parse_control("store_id,lines,amount\nS001,3,3000\n"), STORES),
        "一覧にない店": (GOOD + [row("S999", 1, 100)], control, STORES),
    }
    for name, args in cases.items():
        issues = c.compare(*args)
        assert issues, f"「{name}」を見つけられていない（compare が空を返した）"


def test_3_問題があれば集計しない():
    m = load("main")
    calls = []

    class Fake:
        def __init__(self, stats):
            self.stats = stats

        def read_control(self, day):
            return CONTROL

        def stores(self):
            return STORES

        def raw_stats(self, day):
            return self.stats

        def load_day(self, day):
            calls.append(day)

    day = dt.date(2026, 12, 23)
    try:
        m.run(day, Fake([GOOD[0]]))
    except Exception as e:
        assert type(e).__name__ == "QualityError", f"問題があるときは QualityError を投げる（いまは {type(e).__name__}）"
    else:
        raise AssertionError("店が届いていないのに、run が終わってしまった。QualityError を投げよう")
    assert calls == [], "問題があるときは、load_day を呼ばない（少ない数字のまま集計しない）"
    res = m.run(day, Fake(GOOD))
    assert calls == [day], "問題がなければ、その日で load_day を1回呼ぶ"
    assert res.get("lines") == 5, "結果に、集計した行数（lines）を入れる"


def test_4_何回動いても1日分():
    src = read("job/engines.py")
    bq = src[src.find("class BigQueryEngine"):src.find("class AthenaEngine")]
    ath = src[src.find("class AthenaEngine"):]
    bq_load = bq[bq.find("def load_day"):]
    assert re.search(r"BEGIN\s+TRANSACTION", bq_load) and "COMMIT TRANSACTION" in bq_load, \
        "BigQuery：消すと入れるを、1つのトランザクションに"
    for name, part in (("BigQuery", bq_load), ("Athena", ath[ath.find("def load_day"):])):
        d, i = part.find("DELETE FROM"), part.find("INSERT INTO")
        assert d != -1 and i != -1 and d < i, f"{name}：その日の分を DELETE してから INSERT する（何回動いても1日分）"
    assert "maximum_bytes_billed" in bq, "BigQuery のジョブにも、読む量の上限を付けよう"
