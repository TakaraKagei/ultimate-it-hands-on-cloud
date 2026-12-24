"""CA01-NET-004-H1 のチェック内容（VPC の中だけで引ける名前を作る）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_限定公開ゾーン():
    d = flat(read("infra/dns.tf"))
    assert re.search(r'resource "aws_route53_zone" "\w+" \{ name = var\.zone vpc \{ vpc_id = aws_vpc\.\w+\.id \}', d), \
        "ゾーンに vpc { vpc_id = … } を書くと、その VPC からだけ引ける（プライベートホストゾーン）"


def test_2_レコード():
    d = flat(read("infra/dns.tf"))
    assert re.search(r'name = "api\.factory\.\$\{var\.zone\}" type = "A"', d), "api.factory.<ゾーン> の A レコード"
    assert re.search(r'type = "CNAME" ttl = \d+ records = \["api\.factory\.\$\{var\.zone\}"\]', d), "db を api に向ける CNAME"
    ttls = [int(x) for x in re.findall(r"ttl = (\d+)", d)]
    assert ttls and max(ttls) <= 300, "変えたときにすぐ伝わるよう、社内の名前の TTL は短めに（300秒以下）"


def test_3_隠れてしまう例():
    d = flat(read("infra/dns.tf"))
    assert 'count = var.shadow_zone == "" ? 0 : 1' in d, "公開の名前と同じゾーンは、変数で作るか決められるように（count）"


def test_4_出口のないVPCとVPCのDNS():
    v = flat(read("infra/vpc.tf"))
    assert "enable_dns_support = true" in v, "VPC の DNS（Route 53 Resolver）を使う"
    for bad in ("aws_internet_gateway", "aws_nat_gateway"):
        assert bad not in v, f"{bad} は作らない（名前は、出口がなくても引ける）"
    assert "associate_public_ip_address = false" in v, "サーバーに外の IP アドレスを持たせない"
