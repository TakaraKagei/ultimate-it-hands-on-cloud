"""CA01-DR-003-H1 のチェック内容（大阪に、DB を戻す受け皿を作る）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_大阪で作る():
    p = flat(read("infra/providers.tf"))
    assert 'region = "ap-northeast-3"' in p, "訓練の場所は大阪（ap-northeast-3）"
    assert "ap-northeast-1" not in p, "東京が使えない前提。東京の provider を使わない"


def test_2_東京と重ならないネットワーク():
    n = flat(read("infra/network.tf"))
    m = re.search(r'resource "aws_vpc" "\w+" \{ cidr_block = "([\d./]+)"', n)
    assert m and not m.group(1).startswith("10.30."), "東京の VPC（10.30.0.0/16）と重ならない範囲に"


def test_3_DBを戻す先():
    n = flat(read("infra/network.tf"))
    assert re.search(r"resource \"aws_db_subnet_group\".*subnet_ids = aws_subnet\.\w+\[\*\]\.id", n), "サブネットグループ（2つのゾーンのサブネット）"
    assert re.search(r'resource "aws_subnet" "\w+" \{ count = 2', n), "サブネットは2つのアベイラビリティゾーンに"


def test_4_つなげるのは手元だけ():
    n = flat(read("infra/network.tf"))
    assert 'cidr_blocks = ["${var.my_ip}/32"]' in n, "DB につなげるのは、手元の PC の IP アドレスだけ"
    assert "aws_db_instance" not in n, "DB そのものは Terraform で作らない（訓練でバックアップから作る）"
