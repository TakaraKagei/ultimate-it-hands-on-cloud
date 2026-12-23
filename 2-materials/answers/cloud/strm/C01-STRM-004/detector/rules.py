"""センサーの値を見て、知らせるべきかを決める（クラウドに依存しない部分）"""
import datetime as dt
import json

HOT_C = 35.0           # これ以上は、作物が傷む
LATE_S = 120           # 2分より遅れて届いた値では、知らせない（いまの状態ではない）
REQUIRED = ("device_id", "house_id", "seq", "measured_at", "temp_c")


class BadReading(ValueError):
    pass


def parse(raw: bytes) -> dict:
    try:
        r = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as e:
        raise BadReading(f"JSON ではない: {e}") from e
    missing = [k for k in REQUIRED if k not in r]
    if missing:
        raise BadReading(f"項目がない: {missing}")
    try:
        r["_at"] = dt.datetime.fromisoformat(r["measured_at"])
        r["temp_c"] = float(r["temp_c"])
    except (TypeError, ValueError) as e:
        raise BadReading(f"形がおかしい: {e}") from e
    if r["_at"].tzinfo is None:
        raise BadReading("measured_at にタイムゾーンがない")
    return r


def judge(r: dict, now: dt.datetime) -> dict:
    """1件の値の判定。key は重複を見分けるための名前
    seq はセンサーの再起動で1に戻る。送り直しでも変わらない measured_at を足して、ぶつからないようにする"""
    delay = (now - r["_at"]).total_seconds()
    return {
        "key": f'{r["device_id"]}#{r["seq"]}#{r["measured_at"]}',
        "house": r["house_id"],
        "hot": r["temp_c"] >= HOT_C,
        "late": delay > LATE_S,
        "future": delay < -60,  # 機械の時計が進んでいる
        "delay_s": round(delay, 1),
    }
