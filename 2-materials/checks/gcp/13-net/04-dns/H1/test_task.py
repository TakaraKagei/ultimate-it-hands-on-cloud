"""CG01-NET-004-H1 のチェック内容（VPC の中だけで引ける名前を作る）。"""

import re

from helpers import read


def flat(text):
    return re.sub(r"\s+", " ", text)


def test_1_限定公開ゾーン():
    d = flat(read("infra/dns.tf"))
    assert 'visibility = "private"' in d and "private_visibility_config" in d, "限定公開ゾーン（visibility = \"private\"）"
    assert "network_url = google_compute_network." in d, "見えるのは、この VPC からだけ"
    assert 'dns_name = "${var.zone}."' in d, "Cloud DNS の名前は、最後に . を付ける"


def test_2_レコード():
    d = flat(read("infra/dns.tf"))
    assert re.search(r'name = "api\.factory\.\$\{var\.zone\}\." type = "A"', d), "api.factory.<ゾーン>. の A レコード"
    assert re.search(r'type = "CNAME" ttl = \d+ rrdatas = \["api\.factory\.\$\{var\.zone\}\."\]', d), "db を api に向ける CNAME"
    ttls = [int(x) for x in re.findall(r"ttl = (\d+)", d)]
    assert ttls and max(ttls) <= 300, "変えたときにすぐ伝わるよう、社内の名前の TTL は短めに（300秒以下）"


def test_3_隠れてしまう例():
    d = flat(read("infra/dns.tf"))
    assert 'count = var.shadow_zone == "" ? 0 : 1' in d, "公開の名前と同じゾーンは、変数で作るか決められるように（count）"


def test_4_外のIPアドレスを持たない():
    v = flat(read("infra/vpc.tf"))
    assert "auto_create_subnetworks = false" in v, "カスタムモードの VPC"
    assert "access_config" not in v, "サーバーに外の IP アドレスを持たせない（名前は、出口がなくても引ける）"
    assert "google_compute_router_nat" not in v, "Cloud NAT は作らない"
