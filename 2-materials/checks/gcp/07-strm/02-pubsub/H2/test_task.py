"""CG01-STRM-002-H2 のチェック内容（センサーの健康診断）。"""

import re

from helpers import read


def q():
    return re.sub(r"--[^\n]*", "", read("sql/03_device_health.sql"))


def test_1_重複を除いた値から():
    t = q()
    assert re.search(r"\bFROM\s+\S*readings_clean\b", t, re.I), "重複を除いたビュー（readings_clean）から読む"
    assert re.search(r"\bWHERE\b[^;]*\bmeasured_at\s*>=", t, re.I | re.S), "measured_at で直近に絞る（表は日付の条件が必須）"
    assert re.search(r"GROUP\s+BY\s+device_id", t, re.I), "センサーごと（GROUP BY device_id）にまとめる"


def test_2_止まっている():
    t = q()
    assert re.search(r"MAX\s*\(\s*measured_at\s*\)", t, re.I), "最後に測った時刻（MAX(measured_at)）"
    assert re.search(r"TIMESTAMP_DIFF\s*\(\s*CURRENT_TIMESTAMP\s*\(\s*\)\s*,\s*MAX\s*\(\s*measured_at\s*\)", t, re.I), \
        "いまから何秒、値が来ていないか（silent_s）"


def test_3_遅れと時計():
    t = q()
    assert re.search(r"APPROX_QUANTILES\s*\(\s*delay_s", t, re.I), "遅れは平均ではなく、95%の値（APPROX_QUANTILES）で見る。まとめて遅れる棟が埋もれない"
    assert re.search(r"MIN\s*\(\s*delay_s\s*\)", t, re.I), "遅れがマイナス（MIN(delay_s) < 0）なら、センサーの時計が進んでいる"
