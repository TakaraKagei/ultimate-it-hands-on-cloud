"""CA01-STRM-003-H2 のチェック内容（Kinesis の読み方の設定と、アラーム）。"""

from helpers import TARGET, Terraform, block


def test_1_読み方の設定():
    m = Terraform(TARGET / "infra").resource("aws_lambda_event_source_mapping")
    assert m.get("bisect_batch_on_function_error") is True, "失敗したら、まとまりを半分に分けて原因の値を探す"
    r = m.get("maximum_retry_attempts")
    assert isinstance(r, int) and 0 <= r <= 10, "やり直しの回数を決める（既定の -1 だと、1件の失敗でシャードが止まり続ける）"
    assert m.get("maximum_record_age_in_seconds") not in (None, -1), "古すぎる値は読み飛ばす（maximum_record_age_in_seconds）"
    assert "ReportBatchItemFailures" in str(m.get("function_response_types")), "失敗した値から後だけを読み直す（ReportBatchItemFailures）"
    assert block(block(m, "destination_config"), "on_failure").get("destination_arn"), "諦めた値の行き先（on_failure）"
    assert str(m.get("parallelization_factor", 1)) == "1", "同じセンサーの順番を保つ（parallelization_factor = 1）"


def test_2_アラーム():
    al = Terraform(TARGET / "infra").resources("aws_cloudwatch_metric_alarm")
    hot = next((a for a in al.values() if a.get("metric_name") == "HotReadings"), None)
    assert hot, "HotReadings のアラームを作ろう"
    assert hot.get("datapoints_to_alarm", 0) < hot.get("evaluation_periods", 0), "一度だけでは鳴らさない（3分のうち2回）"
    assert hot.get("treat_missing_data") == "notBreaching", "暑い値がない（指標がない）＝ふつう（notBreaching）"
    silent = next((a for a in al.values() if "IncomingRecords" in str(a)), None)
    assert silent, "Kinesis の IncomingRecords で、全部止まったことを見張るアラームを作ろう"
    assert "FILL(" in str(silent).replace(" ", "").upper(), \
        "何も届かないと指標の点がない。metric_query の FILL(…, 0) で0にして、すぐ判定させる（点がないままだと15分かかった）"
