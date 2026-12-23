"""CA01-EVNT-002-H2 のチェック内容（S3・SQS・Lambda を Terraform で書く）。"""

import re

from helpers import TARGET, Terraform, block, read


def tf():
    return Terraform(TARGET / "infra")


def src():
    return "\n".join(read(f"infra/{n}") for n in ("storage.tf", "queue.tf", "lambda.tf", "variables.tf"))


def test_1_バケットを分けて原本は消す():
    t = tf()
    buckets = t.resources("aws_s3_bucket")
    assert len(buckets) >= 2, "原本と出力のバケットを、別々に作ろう（同じだと、書き出しで通知が来て止まらない）"
    assert t.resources("aws_s3_bucket_public_access_block"), "バケットの直接の公開は止めよう（public access block）"
    lc = t.resource("aws_s3_bucket_lifecycle_configuration")
    rule = block(lc, "rule")
    assert block(rule, "expiration").get("days"), "原本は、決めた日数で消そう（R7・R8）"
    n = t.resource("aws_s3_bucket_notification")
    q = block(n, "queue")
    assert q.get("filter_prefix") == "uploads/", "通知は uploads/ の下だけにしよう"
    assert "aws_s3_bucket.upload" in str(n.get("bucket")), "通知は原本のバケットに付けよう"


def test_2_キューとDLQ():
    t = tf()
    s = src()
    assert re.search(r"maxReceiveCount\s*=\s*([5-9]|\d{2,})", s), "redrive_policy の maxReceiveCount を5以上にして、DLQ へ送ろう"
    assert re.search(r"visibility_timeout_seconds\s*=\s*var\.lambda_timeout\s*\*\s*([6-9]|\d{2,})", s), \
        "可視性タイムアウトは、Lambda のタイムアウトの6倍以上（var.lambda_timeout * 6）"
    pol = t.data("aws_iam_policy_document").get("jobs") or {}
    st = block(pol, "statement")
    assert "s3.amazonaws.com" in str(block(st, "principals").get("identifiers")), "キューに送れるのは S3（s3.amazonaws.com）"
    assert "aws:SourceArn" in str(st.get("condition")), "aws:SourceArn の条件で、自分のバケットからだけ送れるようにしよう"
    alarm = t.resource("aws_cloudwatch_metric_alarm")
    assert "dlq" in str(alarm.get("dimensions")), "DLQ にメッセージが入ったら鳴るアラームを作ろう（R4）"


def test_3_失敗した写真だけやり直す():
    t = tf()
    esm = t.resource("aws_lambda_event_source_mapping")
    assert esm.get("function_response_types") == ["ReportBatchItemFailures"], \
        "function_response_types = [\"ReportBatchItemFailures\"]。ないと、1枚の失敗で10枚まとめてやり直しになる"
    sc = block(esm, "scaling_config")
    assert sc.get("maximum_concurrency"), "scaling_config の maximum_concurrency で、同時に動く数を、アカウントの空きより小さく"
    fn = t.resource("aws_lambda_function")
    assert fn.get("architectures") == ["arm64"] and fn.get("layers"), "arm64 と、Pillow のレイヤー"


def test_4_最小の権限():
    pol = tf().data("aws_iam_policy_document").get("fn") or {}
    text = str(pol)
    assert "s3:*" not in text and "dynamodb:*" not in text and "\"*\"" not in text, "* を使わず、要る操作だけを書こう"
    assert "uploads/*" in text, "原本は uploads/ の下だけ読めるように"
    assert "thumb/*" in text and "display/*" in text, "出力は thumb/ と display/ の下だけ書けるように"
    assert "s3:PutObject" in text and "upload.arn}/uploads" not in text.split("s3:PutObject")[1][:200], \
        "原本のバケットには書けないように（書けると、ループの元になる）"
