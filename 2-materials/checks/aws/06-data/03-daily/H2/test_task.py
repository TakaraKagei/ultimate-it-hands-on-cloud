"""CA01-DATA-003-H2 のチェック内容（毎朝6時に動かす仕組みと、失敗に気づく仕組み）。"""

import json
import re

from helpers import TARGET, Terraform


def tf():
    return Terraform(TARGET / "infra")


def test_1_時刻とやり直し():
    t = tf()
    s = t.resource("aws_scheduler_schedule")
    assert s.get("schedule_expression_timezone") == "Asia/Tokyo", "時刻帯は Asia/Tokyo（書かないと UTC）"
    assert re.fullmatch(r"cron\(0 [0-8] \* \* \? \*\)", s.get("schedule_expression", "")), "9時より前に、毎日1回（cron(0 6 * * ? *)）"
    inv = t.resource("aws_lambda_function_event_invoke_config")
    assert inv.get("maximum_retry_attempts") == 0, "品質の問題は、やり直しても直らない。Lambda の非同期のやり直しを0回に"


def test_2_失敗に気づく():
    t = tf()
    a = t.resource("aws_cloudwatch_metric_alarm")
    assert a.get("metric_name") == "Errors" and a.get("namespace") == "AWS/Lambda", "Lambda の Errors を見張る"
    assert a.get("alarm_actions"), "アラームから SNS などで知らせる"
    f = t.resource("aws_lambda_function")
    assert f.get("timeout", 3) >= 60, "Athena のクエリを待つので、タイムアウトは長めに（例：300秒）"


def test_3_権限():
    pol = json.dumps(tf().data("aws_iam_policy_document").get("job"), ensure_ascii=False)
    assert pol != "null", "data \"aws_iam_policy_document\" \"job\" を書こう"
    assert '"*"' not in pol, "Resource に * を使わない"
    assert "athena:StartQueryExecution" in pol and "glue:UpdateTable" in pol, \
        "Athena を流す権限と、Iceberg の書き込みに要る glue:UpdateTable"
    assert "raw/*" in pol and "curated/*" in pol, "S3 は、読む場所（raw/）と書く場所（curated/）を分けて許す"
    assert not re.search(r'PutObject[^\]]*raw/', pol), "届いたまま（raw/）には書かせない"
