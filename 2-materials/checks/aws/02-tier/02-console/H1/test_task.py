"""CA01-TIER-002-H1 のチェック内容（3層のネットワークを確かめるスクリプト）。

クラウドにはつながず、スクリプトの書き方を読み取って確かめる。
"""

import re

from helpers import read


def code():
    """コメントを除いた中身。"""
    return "\n".join(l for l in read("netcheck.sh").splitlines() if not l.lstrip().startswith("#"))


def test_1_VPCは名前で受け取る():
    c = code()
    assert re.search(r"\$\{?VPC_NAME", c), "VPC は環境変数 VPC_NAME（Name タグ）で受け取ろう"
    assert not re.search(r"vpc-[0-9a-f]{8,}", c), "VPC の ID を書き込まない（作り直すと変わる）"
    assert "describe-vpcs" in c and "tag:Name" in c, "aws ec2 describe-vpcs の --filters Name=tag:Name,... で VPC を探そう"


def test_2_3つの層が2つ以上のゾーンにある():
    c = code()
    for tier in ("public", "app", "db"):
        assert tier in c, f"{tier} のサブネットも調べよう"
    assert "describe-subnets" in c and "AvailabilityZone" in c, "describe-subnets でサブネットのゾーン（AvailabilityZone）を数えよう"


def test_3_層ごとの外への道():
    c = code()
    assert "describe-route-tables" in c and "0.0.0.0/0" in c, "ルートテーブルの 0.0.0.0/0 の行き先を調べよう"
    assert "igw-" in c, "公開サブネットは igw-（インターネットゲートウェイ）へ、アプリは igw- 以外へ、を確かめよう"
    assert "association.subnet-id" in c, "サブネットに関連付けられたルートテーブルを、association.subnet-id で探そう"
    assert "association.main" in c, "関連付けのないサブネットは、メインのルートテーブルを使う。それも調べよう"


def test_4_パブリックIPとセキュリティグループ():
    c = code()
    assert "MapPublicIpOnLaunch" in c, "アプリとデータベースのサブネットが、パブリック IP を自動で付けないか（MapPublicIpOnLaunch）を確かめよう"
    assert "describe-security-group-rules" in c, "describe-security-group-rules で、ルールを1つずつ調べよう"
    assert "CidrIpv4" in c, "データベースへの許可が、IP の範囲（CidrIpv4）ではなく、セキュリティグループで書かれているかを確かめよう"
    assert re.search(r"\b22\b", c), "アプリのセキュリティグループで、22番（SSH）が開いていないかを確かめよう"


def test_5_失敗したら0以外で終わる():
    c = code()
    assert re.search(r"exit\s+\"?\$\{?fail", c), "最後に exit $fail のようにして、NG が1つでもあれば 0 以外で終わろう"
