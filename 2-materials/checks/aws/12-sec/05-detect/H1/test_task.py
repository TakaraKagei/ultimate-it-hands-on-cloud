"""CA01-SEC-005-H1 のチェック内容（GuardDuty と AWS Config で、怪しい動きと設定の誤りに気づく）。"""

import re

from helpers import TARGET, Terraform, read

TF = None


def tf():
    global TF
    TF = TF or Terraform(TARGET / "infra")
    return TF


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_怪しい動き():
    d = tf().resource("aws_guardduty_detector")
    assert d is not None, "GuardDuty の検出器を作ろう（aws_guardduty_detector）"
    assert d.get("enable") is True, "enable = true"


def test_2_記録するもの():
    r = tf().resource("aws_config_configuration_recorder")
    assert r is not None, "Config の記録（aws_config_configuration_recorder）"
    g = r["recording_group"][0] if isinstance(r.get("recording_group"), list) else r.get("recording_group", {})
    assert g.get("all_supported") is False, "全部の種類を記録すると、項目の数だけ費用がかかる。守りたい種類だけにしよう"
    assert "var.recorded_types" in flat(read("infra/config.tf")) or g.get("resource_types"), "記録する種類を決めよう"
    assert "INCLUSION_BY_RESOURCE_TYPES" in read("infra/config.tf"), "recording_strategy の use_only"
    assert tf().resource("aws_config_delivery_channel") is not None, "記録を置く先（配信チャネル）"
    assert tf().resource("aws_config_configuration_recorder_status") is not None, "記録を始める（recorder_status の is_enabled）"


def test_3_記録の置き場所():
    c = flat(read("infra/config.tf"))
    for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"):
        assert f"{k} = true" in c, f"Config のバケットにも、パブリックアクセスのブロック：{k}"
    assert "config.amazonaws.com" in c and "s3:PutObject" in c, "Config が書けるバケットポリシー"
    assert "AWS:SourceAccount" in c, "書けるのは、自分のアカウントの Config だけに絞ろう（AWS:SourceAccount）"
    assert "AWS_ConfigRole" in c, "Config が設定を読むロールに、AWS_ConfigRole を付けよう"


def test_4_決まり():
    c = read("infra/config.tf")
    for rule in ("INCOMING_SSH_DISABLED", "S3_BUCKET_PUBLIC_READ_PROHIBITED", "S3_BUCKET_VERSIONING_ENABLED"):
        assert rule in c, f"AWS が用意した決まり {rule} を使おう"
    assert "aws_config_config_rule" in c and 'owner = "AWS"' in flat(c).replace("owner             =", "owner ="), "owner = \"AWS\"（用意されたルール）"


def test_5_すぐ知らせる():
    a = flat(read("infra/alerts.tf"))
    assert "aws.guardduty" in a and "GuardDuty Finding" in a, "GuardDuty の検出結果を EventBridge で拾う"
    assert re.search(r'numeric = \[">=", (var\.\w+|7)\]', a), "重大度 7 以上（High・Critical）だけ知らせよう（numeric の比較）"
    assert "aws.config" in a and "Config Rules Compliance Change" in a and "NON_COMPLIANT" in a, \
        "Config の決まりに合わなくなったときに知らせよう"
    assert "aws_cloudwatch_event_target" in a and "aws_sqs_queue_policy" in a, "知らせる先と、EventBridge が送れる権限"
