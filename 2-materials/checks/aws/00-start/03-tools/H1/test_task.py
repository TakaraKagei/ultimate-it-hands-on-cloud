"""CA01-START-003-H1 のチェック内容（Terraform の土台：バージョン・状態ファイル・印）。"""

import re

from helpers import TARGET, Terraform, block


def tf():
    return Terraform(TARGET / "infra")


def test_1_バージョンを固定する():
    t = tf()
    required = [b.get("required_version") for b in t.blocks.get("terraform", []) if b.get("required_version")]
    assert required, "terraform ブロックに required_version を書こう（例：\">= 1.10\"）"
    rp = t.required_providers()
    assert "aws" in rp, "required_providers に aws を書こう"
    assert rp["aws"].get("source") == "hashicorp/aws", "aws の source は hashicorp/aws"
    version = str(rp["aws"].get("version", ""))
    assert re.fullmatch(r"~>\s*6(\.\d+)*", version.strip()), f"aws の version は \"~> 6.0\" のように、メジャー番号を固定しよう（今は {version or 'なし'}）"


def test_2_状態ファイルをS3に置いてロックする():
    b = tf().backend()
    assert "s3" in b, "backend は \"s3\" にしよう"
    s3 = b["s3"]
    for key in ("bucket", "key", "region"):
        assert s3.get(key), f"backend \"s3\" に {key} を書こう"
    assert s3.get("use_lockfile") is True, "use_lockfile = true にして、同時に2人が変えないようにロックしよう"
    assert s3.get("encrypt") is True, "encrypt = true にして、状態ファイルを暗号化しよう（秘密の値が入ることがある）"
    assert "dynamodb_table" not in s3, "dynamodb_table は非推奨になった。use_lockfile を使おう"


def test_3_作るものすべてに印を付ける():
    providers = tf().providers("aws")
    assert providers, "provider \"aws\" を書こう"
    tags = block(providers[0], "default_tags").get("tags") or {}
    assert tags.get("project") == "uitho-cloud", "provider \"aws\" の default_tags で、project = \"uitho-cloud\" を付けよう"
    assert providers[0].get("region") == "ap-northeast-1", "provider \"aws\" の region は ap-northeast-1（東京）にしよう"


def test_4_印の付いたものをまとめるグループを作る():
    groups = tf().resources("aws_resourcegroups_group")
    assert groups, "main.tf に、印の付いたものを一覧にする aws_resourcegroups_group を書こう"
    q = str(list(groups.values())[0])
    assert "uitho-cloud" in q and "project" in q, "resource_query で、タグ project=uitho-cloud の付いたものを集めよう"


def test_5_IDをファイルに書かない():
    for f in (TARGET / "infra").glob("*.tf"):
        assert not re.search(r"(?<!\d)\d{12}(?!\d)", f.read_text(encoding="utf-8")), f"{f.name} に12けたのアカウントIDを書かない"
