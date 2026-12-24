"""CG01-NET-001-H2 のチェック内容（アドレスの計画を、プログラムで確かめる）。"""

from helpers import WORKSPACE, load, load_yaml

CURRENT = WORKSPACE / "gcp" / "13-net" / "data"


def test_1_重なり():
    c = load("cidr_plan")
    assert c.overlaps([("a", "10.0.0.0/16"), ("b", "10.0.128.0/17"), ("c", "10.1.0.0/16")]) == [("a", "b")]
    assert c.overlaps([("a", "192.168.1.0/24"), ("b", "192.168.10.0/24")]) == [], "/24 が別なら重ならない"


def test_2_使えるアドレスと空き():
    c = load("cidr_plan")
    assert c.usable("10.0.0.0/24", 4) == 252, "Google Cloud はサブネットごとに4つ使う"
    assert c.next_free("10.16.0.0/12", ["10.16.0.0/16", "10.17.0.0/16"], 16) == "10.18.0.0/16"
    assert c.next_free("10.0.0.0/24", ["10.0.0.0/24"], 25) is None, "空きがなければ None"


def test_3_計画を確かめる():
    c = load("cidr_plan")
    good = {"sites": [{"name": "hq", "cidr": "192.168.1.0/24"}],
            "cloud": {"supernet": "10.16.0.0/12", "reserved_per_subnet": 4, "vpcs": [
                {"name": "prod", "mode": "custom", "cidr": "10.16.0.0/16", "subnets": [
                    {"name": "a", "cidr": "10.16.0.0/24", "region": "asia-northeast1", "hosts": 100,
                     "private_google_access": True}]}]}}
    assert c.check(good) == [], "問題のない計画では、何も出さない"


def test_4_いまの計画():
    c = load("cidr_plan")
    kinds = sorted(i.split()[0] for i in c.check(load_yaml("current.yml", CURRENT)))
    assert kinds.count("OVERLAP") == 5, f"重なりは5つ（いまは {kinds.count('OVERLAP')}）"
    for k, n in {"AUTO_RANGE": 1, "AUTO_MODE": 1, "NO_PGA": 2, "TOO_SMALL": 2, "OUTSIDE": 1}.items():
        assert kinds.count(k) == n, f"{k} は {n} つ。見つけたもの：{kinds}"
