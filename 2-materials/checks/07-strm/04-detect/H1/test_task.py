"""C01-STRM-004-H1 のチェック内容（判定のルールと、AWS の検知役）。"""

import datetime as dt
import importlib.util
import json
import re
import sys

from helpers import TARGET, Terraform, block, read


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


def test_3_読み方の設定():
    m = Terraform(TARGET / "infra").resource("aws_lambda_event_source_mapping")
    assert m.get("bisect_batch_on_function_error") is True, "失敗したら、まとまりを半分に分けて原因の値を探す"
    r = m.get("maximum_retry_attempts")
    assert isinstance(r, int) and 0 <= r <= 10, "やり直しの回数を決める（既定の -1 だと、1件の失敗でシャードが止まり続ける）"
    assert m.get("maximum_record_age_in_seconds") not in (None, -1), "古すぎる値は読み飛ばす（maximum_record_age_in_seconds）"
    assert "ReportBatchItemFailures" in str(m.get("function_response_types")), "失敗した値から後だけを読み直す（ReportBatchItemFailures）"
    assert block(block(m, "destination_config"), "on_failure").get("destination_arn"), "諦めた値の行き先（on_failure）"
    assert str(m.get("parallelization_factor", 1)) == "1", "同じセンサーの順番を保つ（parallelization_factor = 1）"


def test_4_検知役とアラーム():
    code = read("detector/aws_handler.py")
    assert "batchItemFailures" in code, "失敗した値を batchItemFailures で返す"
    assert re.search(r"except\s+BadReading", code), "壊れた値は記録して先へ進む（やり直しても直らない）"
    assert "attribute_not_exists" in code, "同じ値を2回数えない（条件付きの書き込み）"
    assert "CloudWatchMetrics" in code, "EMF（_aws.CloudWatchMetrics）で指標を作る"
    al = Terraform(TARGET / "infra").resources("aws_cloudwatch_metric_alarm")
    hot = next((a for a in al.values() if a.get("metric_name") == "HotReadings"), None)
    assert hot, "HotReadings のアラームを作ろう"
    assert hot.get("datapoints_to_alarm", 0) < hot.get("evaluation_periods", 0), "一度だけでは鳴らさない（3分のうち2回）"
    assert hot.get("treat_missing_data") == "notBreaching", "暑い値がない（指標がない）＝ふつう（notBreaching）"
    silent = next((a for a in al.values() if "IncomingRecords" in str(a)), None)
    assert silent, "Kinesis の IncomingRecords で、全部止まったことを見張るアラームを作ろう"
    assert "FILL(" in str(silent).replace(" ", "").upper(), \
        "何も届かないと指標の点がない。metric_query の FILL(…, 0) で0にして、すぐ判定させる（点がないままだと15分かかった）"
