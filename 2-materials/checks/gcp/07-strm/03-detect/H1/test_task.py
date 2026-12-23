"""CG01-STRM-003-H1 のチェック内容（判定のルールと、検知役の Cloud Run）。"""

import datetime as dt
import importlib.util
import json
import re
import sys

from helpers import TARGET, read


def rules():
    sys.path.insert(0, str(TARGET / "detector"))
    spec = importlib.util.spec_from_file_location("rules_under_test", TARGET / "detector" / "rules.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


NOW = dt.datetime(2026, 12, 23, 4, 0, tzinfo=dt.timezone.utc)  # 13:00（日本時間）


def reading(**kw):
    r = {"device_id": "H05-N2", "house_id": "H05", "seq": 10, "measured_at": "2026-12-23T12:59:50+09:00", "temp_c": 36.0}
    r.update(kw)
    return json.dumps(r).encode()


def test_1_判定():
    m = rules()
    j = m.judge(m.parse(reading()), NOW)
    assert j["hot"] is True and j["late"] is False, "10秒前の36℃は、暑い・遅れていない"
    assert j["key"] == "H05-N2#10#2026-12-23T12:59:50+09:00", \
        "key は「device_id#seq#measured_at」。seq は再起動で1に戻るので、measured_at も入れる"
    assert m.judge(m.parse(reading(temp_c=34.9)), NOW)["hot"] is False, "35℃より低ければ暑くない"
    assert m.judge(m.parse(reading(temp_c=35.0)), NOW)["hot"] is True, "35℃ちょうどは暑い（以上）"
    old = m.judge(m.parse(reading(measured_at="2026-12-23T12:50:00+09:00")), NOW)
    assert old["late"] is True, "10分前に測った値は、遅れて届いた値（知らせない）"


def test_2_壊れた値():
    m = rules()
    for bad, why in [(b"not json", "JSON でない"), (reading()[:-1], "途中で切れた JSON"),
                     (json.dumps({"device_id": "H01-N1"}).encode(), "項目が足りない"),
                     (reading(measured_at="きのう"), "時刻が読めない"),
                     (reading(measured_at="2026-12-23T12:59:50"), "タイムゾーンがない")]:
        try:
            m.parse(bad)
        except m.BadReading:
            continue
        except Exception as e:  # noqa: BLE001
            raise AssertionError(f"{why}値は BadReading にする（{type(e).__name__} が出た）") from None
        raise AssertionError(f"{why}値は BadReading にする")


def test_3_検知役():
    code = read("detector/main.py")
    assert re.search(r"\.create\s*\(", code) and "AlreadyExists" in code, \
        "Firestore の create（同じ名前があれば失敗）で、2回目の配達を数えない"
    blk = re.search(r"except\s+BadReading[^\n]*\n((?:[ \t]{8,}[^\n]*\n)+)", code)
    assert blk and re.search(r"return\s*\(\s*\"\"\s*,\s*204\s*\)", blk.group(1)), \
        "壊れた値は記録して 204 を返す（500 を返すと、Pub/Sub が送り直し続ける）"
    m = re.search(r"if\s+j\[\"hot\"\]\s*:([\s\S]*?)log\(\s*\"ERROR\"", code) or re.search(r"elif\s+j\[\"hot\"\]\s*:([\s\S]*?)log\(\s*\"ERROR\"", code)
    assert m and "first_time" in m.group(1), "重複を確かめるのは、暑い値だけ（全部だと Firestore の無料枠を超える）"
