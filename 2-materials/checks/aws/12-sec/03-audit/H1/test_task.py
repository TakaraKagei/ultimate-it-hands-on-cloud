"""CA01-SEC-003-H1 のチェック内容（CloudTrail で記録し、危ない操作をすぐ知る）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_記録():
    t = flat(read("infra/trail.tf"))
    assert "aws_cloudtrail" in t and "enable_log_file_validation = true" in t, "記録の書き換えを確かめられるように"
    assert '"AWS::S3::Object"' in t and "starts_with" in t, "写真のバケットのデータイベント（だれが写真を見たか）を記録しよう"
    assert '"Management"' in t and 'readOnly" equals = ["false"]' in t.replace("field = ", "").replace('field_selector { "', '"'), \
        "管理の操作（書き込み）も記録しよう。記録している証跡がないと、EventBridge に届かなかった"


def test_2_記録の置き場所():
    t = flat(read("infra/trail.tf"))
    for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"):
        assert f"{k} = true" in t, f"記録のバケットにも、パブリックアクセスのブロック：{k}"
    assert re.search(r"expiration \{ days = (var\.\w+|\d+)", t), "決めた日数（400日）で消えるように"
    assert '"aws:SourceArn"' in t, "CloudTrail が書けるのは、この証跡からだけ（aws:SourceArn）"
    assert "s3:DeleteObject" in t and '"Deny"' in t, "記録を消せないようにしよう（Deny）"


def test_3_すぐ知らせる():
    d = read("infra/detect.tf")
    for e in ("ScheduleKeyDeletion", "DisableKey", "PutKeyPolicy", "PutBucketPolicy", "DeletePublicAccessBlock"):
        assert e in d, f"{e} を知らせよう"
    assert "AWS API Call via CloudTrail" in d, "CloudTrail の記録を EventBridge で拾う"
    assert "aws_cloudwatch_event_target" in d and "aws_sqs_queue_policy" in d, "知らせる先と、EventBridge が送れる権限"
    assert "var.photos_bucket" in d and "var.key_arn" in d, "このシステムのバケットと鍵に対する操作だけに絞ろう"


def test_4_外から使えるもの():
    d = flat(read("infra/detect.tf"))
    assert "aws_accessanalyzer_analyzer" in d and 'type = "ACCOUNT"' in d, "IAM Access Analyzer の外部アクセスの分析（無料）"
