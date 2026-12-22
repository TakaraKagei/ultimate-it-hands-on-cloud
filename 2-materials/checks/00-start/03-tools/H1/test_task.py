"""C01-START-003-H1 のチェック内容（Terraform の土台：バージョン・状態ファイル・印）。"""

import re

from helpers import TARGET, Terraform, block


def aws():
    return Terraform(TARGET / "infra" / "aws")


def gcp():
    return Terraform(TARGET / "infra" / "gcp")


def check_versions(tf, name, major):
    required = [t.get("required_version") for t in tf.blocks.get("terraform", []) if t.get("required_version")]
    assert required, f"{name}：terraform ブロックに required_version を書こう（例：\">= 1.10\"）"
    rp = tf.required_providers()
    assert name in rp, f"required_providers に {name} を書こう"
    assert rp[name].get("source") == f"hashicorp/{name}", f"{name} の source は hashicorp/{name}"
    version = str(rp[name].get("version", ""))
    assert re.fullmatch(rf"~>\s*{major}(\.\d+)*", version.strip()), f"{name} の version は \"~> {major}.0\" のように、メジャー番号を固定しよう（今は {version or 'なし'}）"


def test_1_バージョンを固定する():
    check_versions(aws(), "aws", 6)
    check_versions(gcp(), "google", 8)


def test_2_AWSの状態ファイルをS3に置いてロックする():
    b = aws().backend()
    assert "s3" in b, "infra/aws の backend は \"s3\" にしよう"
    s3 = b["s3"]
    for key in ("bucket", "key", "region"):
        assert s3.get(key), f"backend \"s3\" に {key} を書こう"
    assert s3.get("use_lockfile") is True, "use_lockfile = true にして、同時に2人が変えないようにロックしよう"
    assert s3.get("encrypt") is True, "encrypt = true にして、状態ファイルを暗号化しよう（秘密の値が入ることがある）"
    assert "dynamodb_table" not in s3, "dynamodb_table は非推奨になった。use_lockfile を使おう"


def test_3_Google__Cloudの状態ファイルをCloud__Storageに置く():
    b = gcp().backend()
    assert "gcs" in b, "infra/gcp の backend は \"gcs\" にしよう"
    assert b["gcs"].get("bucket") and b["gcs"].get("prefix"), "backend \"gcs\" に bucket と prefix を書こう"


def test_4_作るものすべてに印を付ける():
    providers = aws().providers("aws")
    assert providers, "provider \"aws\" を書こう"
    tags = block(providers[0], "default_tags").get("tags") or {}
    assert tags.get("project") == "uitho-cloud", "provider \"aws\" の default_tags で、project = \"uitho-cloud\" を付けよう"
    assert providers[0].get("region") == "ap-northeast-1", "provider \"aws\" の region は ap-northeast-1（東京）にしよう"
    g = gcp().providers("google")
    assert g, "provider \"google\" を書こう"
    labels = g[0].get("default_labels") or {}
    assert labels.get("project") == "uitho-cloud", "provider \"google\" の default_labels で、project = \"uitho-cloud\" を付けよう"


def test_5_IDをファイルに書かない():
    tf = gcp()
    project = tf.providers("google")[0].get("project")
    assert str(project).startswith("${var."), "provider \"google\" の project は、変数（var.project_id）にしよう。プロジェクトのIDをファイルに書かない"
    assert "project_id" in tf.variables(), "variable \"project_id\" を書こう"
    assert aws().resources("aws_resourcegroups_group"), "infra/aws/main.tf に、印の付いたものを一覧にするリソースグループを書こう"
    assert gcp().resources("google_pubsub_topic"), "infra/gcp/main.tf に、ラベルを確かめる google_pubsub_topic を書こう"
    for folder in ("aws", "gcp"):
        for f in (TARGET / "infra" / folder).glob("*.tf"):
            assert not re.search(r"(?<!\d)\d{12}(?!\d)", f.read_text(encoding="utf-8")), f"{folder}/{f.name} に12けたのアカウントIDを書かない"
