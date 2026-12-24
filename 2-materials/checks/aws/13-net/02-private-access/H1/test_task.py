"""CA01-NET-002-H1 のチェック内容（出口のない VPC から、エンドポイントだけで AWS のサービスを使う）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_出口のないVPC():
    v = flat(read("infra/vpc.tf"))
    assert "aws_vpc" in v and "aws_subnet" in v, "VPC とサブネットを作ろう"
    for bad in ("aws_internet_gateway", "aws_nat_gateway", "aws_eip"):
        assert bad not in v, f"{bad} は作らない（出口を作らない）"
    assert "0.0.0.0/0" not in v, "ルートにも、セキュリティグループにも 0.0.0.0/0 を書かない"
    assert "enable_dns_hostnames = true" in v, "インターフェース型エンドポイントの名前を使うには、enable_dns_hostnames = true"
    assert len(set(re.findall(r'"ap-northeast-1[a-d]"', v))) >= 2, "サブネットは2つのゾーンに"


def test_2_アプリの出口を絞る():
    v = flat(read("infra/vpc.tf"))
    assert "aws_vpc_security_group_egress_rule" in v, "アプリのセキュリティグループの出口を、規則で書こう"
    assert "prefix_list_id" in v and "com.amazonaws.ap-northeast-1.s3" in v, \
        "S3 への出口は、S3 のアドレスの一覧（マネージドプレフィックスリスト）に絞ろう"


def test_3_エンドポイント():
    e = flat(read("infra/endpoints.tf"))
    assert 'vpc_endpoint_type = "Gateway"' in e and "route_table_ids" in e, "S3 はゲートウェイ型。ルート表につなぐ"
    assert 'vpc_endpoint_type = "Interface"' in e and "private_dns_enabled = true" in e, \
        "STS はインターフェース型。プライベート DNS で、いつもの名前が内側のアドレスを指すように"
    assert "security_group_ids" in e and "from_port = 443" in e, "インターフェース型の口には、VPC の中からの 443 だけを入れる"
    assert "policy" in e and "aws_s3_bucket.data.arn" in e, "エンドポイントのポリシーで、通れるのを自分のバケットだけに"


def test_4_エンドポイントを通らないと読めない():
    s = flat(read("infra/storage.tf"))
    assert '"aws:SourceVpce"' in s and '"Deny"' in s, "バケットポリシーで、エンドポイントを通らない読み書きを断ろう（aws:SourceVpce）"
    for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"):
        assert f"{k} = true" in s, f"パブリックアクセスのブロック：{k} = true"
