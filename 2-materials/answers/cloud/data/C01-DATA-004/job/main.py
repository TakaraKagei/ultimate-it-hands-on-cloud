"""毎朝の集計：前日の CSV を確かめてから、分析用の表と日別の集計に入れる。

Google Cloud：Cloud Run ジョブ（python main.py）。AWS：Lambda（main.handler）。
"""

import datetime as dt
import json
import os
import sys

from checks import compare, parse_control
from engines import yesterday_jst


class QualityError(Exception):
    """届いたデータに問題がある。集計しない（やり直しても直らない。人が確かめる）。"""


def log(severity, message, **fields):
    print(json.dumps({"severity": severity, "message": message, **fields}, ensure_ascii=False), flush=True)


def make_engine():
    if os.environ.get("ENGINE") == "athena":
        from engines import AthenaEngine
        return AthenaEngine(os.environ["DATABASE"], os.environ["WORKGROUP"], os.environ["BUCKET"])
    from engines import BigQueryEngine
    return BigQueryEngine(os.environ["PROJECT_ID"], os.environ["DATASET"], os.environ["BUCKET"])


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


if __name__ == "__main__":
    try:
        run(target_day(os.environ.get("TARGET_DATE") or (sys.argv[1] if len(sys.argv) > 1 else "")), make_engine())
    except QualityError:
        sys.exit(1)  # ジョブを「失敗」にして、アラートで気づけるようにする
