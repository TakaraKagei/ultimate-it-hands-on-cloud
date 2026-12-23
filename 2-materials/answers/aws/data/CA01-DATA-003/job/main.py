"""毎朝の集計：前日の CSV を確かめてから、分析用の表と日別の集計に入れる。

Lambda（main.handler）として動く。EventBridge Scheduler が毎朝呼ぶ。
"""

import datetime as dt
import json
import os

from checks import compare, parse_control
from engines import yesterday_jst


class QualityError(Exception):
    """届いたデータに問題がある。集計しない（やり直しても直らない。人が確かめる）。"""


def log(severity, message, **fields):
    print(json.dumps({"severity": severity, "message": message, **fields}, ensure_ascii=False), flush=True)


def make_engine():
    from engines import AthenaEngine
    return AthenaEngine(os.environ["DATABASE"], os.environ["WORKGROUP"], os.environ["BUCKET"])


def run(day, engine):
    try:
        control = parse_control(engine.read_control(day))
    except Exception as e:  # ファイルがない
        raise QualityError(f"{day}: 照合用の CSV を読めない（{type(e).__name__}）") from e
    stats = engine.raw_stats(day)
    issues = compare(stats, control, engine.stores())
    if issues:
        log("ERROR", f"{day}: 届いたデータに問題があるので、集計しない", day=str(day), issues=issues)
        raise QualityError(f"{day}: {len(issues)}件の問題")
    engine.load_day(day)
    lines = sum(int(r["lines"]) for r in stats)
    log("INFO", f"{day}: 集計した", day=str(day), stores=len(stats), lines=lines)
    return {"day": str(day), "stores": len(stats), "lines": lines}


def target_day(value):
    return dt.date.fromisoformat(value) if value else yesterday_jst()


def handler(event, context):
    return run(target_day((event or {}).get("date")), make_engine())

