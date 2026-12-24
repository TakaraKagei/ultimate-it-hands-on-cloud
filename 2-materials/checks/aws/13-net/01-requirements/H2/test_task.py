"""CA01-NET-001-H2 のチェック内容（アドレスの計画を、プログラムで確かめる）。"""

from helpers import WORKSPACE, load, load_yaml

CURRENT = WORKSPACE / "aws" / "13-net" / "data"


def test_1_重なり():
    c = load("cidr_plan")
    assert c.overlaps([("a", "10.0.0.0/16"), ("b", "10.0.128.0/17"), ("c", "10.1.0.0/16")]) == [("a", "b")]
    assert c.overlaps([("a", "192.168.1.0/24"), ("b", "192.168.10.0/24")]) == [], "/24 が別なら重ならない"


def test_2_使えるアドレスと空き():
    c = load("cidr_plan")
    assert c.usable("10.0.0.0/24", 5) == 251, "AWS はサブネットごとに5つ使う"
    assert c.usable("10.0.0.0/28", 4) == 12
    assert c.next_free("10.16.0.0/12", ["10.16.0.0/16", "10.17.0.0/16"], 16) == "10.18.0.0/16"
    assert c.next_free("10.0.0.0/24", ["10.0.0.0/24"], 25) is None, "空きがなければ None"


def test_3_計画を確かめる():
    c = load("cidr_plan")
    good = {"sites": [{"name": "hq", "cidr": "192.168.1.0/24"}],
            "cloud": {"supernet": "10.16.0.0/12", "reserved_per_subnet": 5, "vpcs": [
                {"name": "prod", "cidr": "10.16.0.0/16", "subnets": [
                    {"name": "a", "cidr": "10.16.0.0/24", "az": "a", "hosts": 100},
                    {"name": "c", "cidr": "10.16.1.0/24", "az": "c", "hosts": 100}]}]}}
    assert c.check(good) == [], "問題のない計画では、何も出さない"


def test_4_いまの計画():
    c = load("cidr_plan")
    issues = c.check(load_yaml("current.yml", CURRENT))
    kinds = sorted(i.split()[0] for i in issues)
    assert kinds.count("OVERLAP") == 5, f"重なりは5つ（いまは {kinds.count('OVERLAP')}）"
    assert kinds.count("TOO_SMALL") == 2 and kinds.count("ONE_AZ") == 2 and kinds.count("OUTSIDE") == 1, f"見つけたもの：{kinds}"
