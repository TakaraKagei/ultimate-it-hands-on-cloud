"""CA01-STRM-002-H2 のチェック内容（権限と、重複を除くビュー）。"""

import re

from helpers import TARGET, Terraform, read


def test_1_Firehoseの権限():
    t = Terraform(TARGET / "infra")
    doc = str(t.data("aws_iam_policy_document").get("firehose") or "")
    assert doc, "Firehose のロールの権限を aws_iam_policy_document \"firehose\" に書こう"
    assert "kinesis:GetRecords" in doc, "ストリームを読む（kinesis:GetRecords など）"
    assert "aws_kinesis_stream" in doc, "読めるのは、このストリームだけ（resources に aws_kinesis_stream の arn）"
    assert "s3:PutObject" in doc, "S3 に書く（s3:PutObject）"
    assert '"*"' not in doc and "'*'" not in doc, "resources に \"*\" を使わない"
    assume = str(t.data("aws_iam_policy_document").get("firehose_assume") or "")
    assert "sts:ExternalId" in assume, "ほかのアカウントの Firehose に使われないよう、sts:ExternalId で自分のアカウントに限る"


def test_2_重複を除くビュー():
    v = re.sub(r"--[^\n]*", "", read("sql/readings_clean.sql"))
    m = re.search(r"PARTITION\s+BY\s+([^)]*?)\s+ORDER\s+BY", v, re.I)
    assert m, "row_number() OVER (PARTITION BY … ORDER BY …) で、同じ値に番号を振ろう"
    keys = {k.strip() for k in m.group(1).split(",")}
    assert {"device_id", "seq", "measured_at"} <= keys, "重複は device_id・seq・measured_at で見分ける（seq は再起動で1に戻る）"
    assert "dt" in keys, "PARTITION BY に dt も入れる。使う側の dt の条件が、表（パーティション）まで届く"
    assert re.search(r"\brn\s*=\s*1\b", v), "番号が1の行だけ残す"
