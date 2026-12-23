"""CA01-STRM-002-H1 のチェック内容（Kinesis → Firehose → S3）。"""

from helpers import TARGET, Terraform, block


def tf():
    return Terraform(TARGET / "infra")


def test_1_ストリーム():
    s = tf().resource("aws_kinesis_stream")
    assert s, "aws_kinesis_stream を作ろう"
    mode = block(s, "stream_mode_details").get("stream_mode", "")
    assert mode == "PROVISIONED", "量が少なく一定なので、プロビジョンド（オンデマンドは1時間ごとの基本料金が高い）"
    assert s.get("encryption_type") == "KMS", "ストリームを暗号化する（encryption_type = \"KMS\"）"
    assert str(s.get("retention_period", "24")) == "24", "保存は24時間（読む側が止まっても1日分は取り戻せる。延ばすと料金が上がる）"


def test_2_測った日で分ける():
    f = tf().resource("aws_kinesis_firehose_delivery_stream")
    assert f, "aws_kinesis_firehose_delivery_stream を作ろう"
    assert block(f, "kinesis_source_configuration"), "Kinesis のストリームから読む（kinesis_source_configuration）"
    s3 = block(f, "extended_s3_configuration")
    prefix = str(s3.get("prefix", ""))
    assert "partitionKeyFromQuery:dt" in prefix, "prefix に !{partitionKeyFromQuery:dt}（測った日）。!{timestamp:…} は届いた時刻"
    assert "!{timestamp:" not in prefix, "データの置き場所に、届いた時刻（!{timestamp:…}）を使わない"
    assert s3.get("error_output_prefix"), "動的パーティションでは、error_output_prefix が必須（キーを取り出せない値の行き先）"
    dp = block(s3, "dynamic_partitioning_configuration")
    assert str(dp.get("enabled")).lower() == "true", "dynamic_partitioning_configuration を有効に"
    text = str(s3)
    assert "measured_at" in text and "MetadataExtraction" in text, "MetadataExtraction（JQ）で、measured_at から日付を取り出す"


def test_3_ファイルの数():
    s3 = block(tf().resource("aws_kinesis_firehose_delivery_stream"), "extended_s3_configuration")
    iv = s3.get("buffering_interval")
    assert iv is not None, "buffering_interval を決めよう"
    iv = str(iv)
    if "var." in iv:
        iv = iv.split("var.")[1].strip("}")
        iv = str((tf().variables().get(iv) or {}).get("default", "0"))
    assert int(iv) >= 300, "知らせは別の仕組み（04）で出す。S3 は急がないので、間隔を長く（300秒以上）してファイルの数を減らす（1,000個ごとに料金）"
    assert s3.get("compression_format") == "GZIP", "圧縮して書く（GZIP）"


def test_4_読む側():
    t = tf().resource("aws_glue_catalog_table")
    assert t, "Athena で読む Glue の表を作ろう"
    p = t.get("parameters") or {}
    assert p.get("projection.enabled") == "true", "パーティション射影で、新しい日を登録しなくても読めるように"
    rng = str(p.get("projection.dt.range", ""))
    assert "NOW+" in rng.replace(" ", ""), "範囲の終わりは NOW+1DAYS のように少し先まで（時計が進んだセンサーの値も読める）"
    w = tf().resource("aws_athena_workgroup")
    assert w and "bytes_scanned_cutoff_per_query" in str(w), "ワークグループで、1回に読める量の上限を付ける"
