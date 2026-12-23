"""CA01-DATA-002-H1 のチェック内容（S3・Glue・Athena のデータレイク）。"""

from helpers import TARGET, Terraform, block


def tf():
    return Terraform(TARGET / "infra")


def test_1_バケット():
    t = tf()
    t.resource("aws_s3_bucket")
    pab = t.resource("aws_s3_bucket_public_access_block")
    assert all(pab.get(k) is True for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")), \
        "公開のブロックは4つとも true"
    rules = t.resource("aws_s3_bucket_lifecycle_configuration").get("rule", [])
    assert any("athena-results" in str(r.get("filter")) and r.get("expiration") for r in rules), \
        "クエリの結果（athena-results/）は、日数を決めて消す"


def test_2_届いたままの表とパーティション射影():
    tables = tf().resources("aws_glue_catalog_table")
    raw = tables.get("raw_sales")
    assert raw, "aws_glue_catalog_table.raw_sales を書こう"
    p = raw.get("parameters") or {}
    assert p.get("skip.header.line.count") == "1", "CSV の見出しの1行を飛ばす"
    assert p.get("projection.enabled") == "true" and p.get("projection.dt.type") == "date", \
        "パーティション射影（projection.enabled・projection.dt.type = date）で、dt を登録せずに使う"
    assert p.get("projection.dt.format") == "yyyy-MM-dd", "dt の形は yyyy-MM-dd"
    assert "dt=$${dt}" in str(p.get("storage.location.template", "")), \
        "storage.location.template に …/dt=$${dt}/（Terraform の中では $$ で $ を書く）"
    keys = [k.get("name") for k in raw.get("partition_keys", [])]
    assert keys == ["dt"], "パーティションの列は dt"


def test_3_分析担当のワークグループ():
    wgs = tf().resources("aws_athena_workgroup")
    an = wgs.get("analysts")
    assert an, "aws_athena_workgroup.analysts を書こう"
    c = block(an, "configuration")
    assert c.get("enforce_workgroup_configuration") is True, "結果の置き場所と暗号化を、使う人が変えられないように（強制）"
    assert c.get("bytes_scanned_cutoff_per_query"), "1回のクエリで読める量の上限（bytes_scanned_cutoff_per_query）"
    enc = block(block(c, "result_configuration"), "encryption_configuration")
    assert enc.get("encryption_option") in ("SSE_S3", "SSE_KMS", "CSE_KMS"), "クエリの結果を暗号化する"


def test_4_加工の係のワークグループ():
    wgs = tf().resources("aws_athena_workgroup")
    etl = wgs.get("etl")
    assert etl, "加工（CTAS）用に aws_athena_workgroup.etl を分けよう"
    c = block(etl, "configuration")
    assert c.get("enforce_workgroup_configuration") is False, \
        "強制するワークグループでは、保存先（location）付きの CTAS が断られる。加工の係は強制しない"
    assert c.get("bytes_scanned_cutoff_per_query"), "加工の係にも、上限は付ける"
