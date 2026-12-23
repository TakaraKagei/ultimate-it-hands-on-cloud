"""C01-DATA-004-H2 のチェック内容（毎朝6時に動かす仕組みと、失敗に気づく仕組み）。"""

import json
import re

from helpers import TARGET, Terraform, block, read


def tf():
    return Terraform(TARGET / "infra")


def code(name):
    return "\n".join(l for l in read(name).splitlines() if not l.lstrip().startswith("#"))


def test_1_AWS_の時刻とやり直し():
    t = tf()
    s = t.resource("aws_scheduler_schedule")
    assert s.get("schedule_expression_timezone") == "Asia/Tokyo", "時刻帯は Asia/Tokyo（書かないと UTC）"
    assert re.fullmatch(r"cron\(0 [0-8] \* \* \? \*\)", s.get("schedule_expression", "")), "9時より前に、毎日1回（cron(0 6 * * ? *)）"
    inv = t.resource("aws_lambda_function_event_invoke_config")
    assert inv.get("maximum_retry_attempts") == 0, "品質の問題は、やり直しても直らない。Lambda の非同期のやり直しを0回に"


def test_2_AWS_の失敗に気づく():
    t = tf()
    a = t.resource("aws_cloudwatch_metric_alarm")
    assert a.get("metric_name") == "Errors" and a.get("namespace") == "AWS/Lambda", "Lambda の Errors を見張る"
    assert a.get("alarm_actions"), "アラームから SNS などで知らせる"
    f = t.resource("aws_lambda_function")
    assert f.get("timeout", 3) >= 60, "Athena のクエリを待つので、タイムアウトは長めに（例：300秒）"


def test_3_AWS_の権限():
    pol = json.dumps(tf().data("aws_iam_policy_document").get("job"), ensure_ascii=False)
    assert pol != "null", "data \"aws_iam_policy_document\" \"job\" を書こう"
    assert '"*"' not in pol, "Resource に * を使わない"
    assert "athena:StartQueryExecution" in pol and "glue:UpdateTable" in pol, \
        "Athena を流す権限と、Iceberg の書き込みに要る glue:UpdateTable"
    assert "raw/*" in pol and "curated/*" in pol, "S3 は、読む場所（raw/）と書く場所（curated/）を分けて許す"
    assert not re.search(r'PutObject[^\]]*raw/', pol), "届いたまま（raw/）には書かせない"


def test_4_Google_Cloud_のジョブとスケジュール():
    d = code("deploy_gcp.sh")
    assert "set -euo pipefail" in d
    assert re.search(r"run jobs deploy", d) and "--max-retries 0" in d, "Cloud Run ジョブは --max-retries 0（品質の問題はやり直さない）"
    assert re.search(r'--time-zone\s+"?Asia/Tokyo', d), "Scheduler の時刻帯は Asia/Tokyo"
    assert re.search(r"jobs/\$JOB:run|jobs/[\w${}-]+:run", d), "Scheduler は、ジョブの :run の URI を呼ぶ"
    assert re.search(r"run jobs add-iam-policy-binding.*\n?.*roles/run.invoker", d), \
        "Scheduler のサービスアカウントには、このジョブの run.invoker だけ"
    assert "roles/bigquery.dataEditor" in d and "ON SCHEMA" in d, "ジョブの書き込みは、このデータセットだけ（GRANT … ON SCHEMA）"
    c = code("cleanup_gcp.sh")
    for what in ("scheduler jobs delete", "run jobs delete", "service-accounts delete"):
        assert what in c, f"cleanup_gcp.sh で {what} も"
