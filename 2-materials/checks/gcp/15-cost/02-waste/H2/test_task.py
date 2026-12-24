"""CG01-COST-002-H2 のチェック内容（使っていないリソースを見つける）。"""

import json

from helpers import WORKSPACE, load

P = {"pd_standard_gb_month": 0.052, "pd_balanced_gb_month": 0.13, "snapshot_gb_month": 0.064,
     "idle_ip_hour": 0.015, "hours_per_month": 730}
T = "https://www.googleapis.com/compute/v1/projects/p/zones/z/diskTypes/"


def mod():
    return load("waste")


def ids(found):
    return sorted(f["id"] for f in found)


def test_1_ディスクとIPアドレス():
    m = mod()
    disks = [{"name": "a", "sizeGb": "100", "type": T + "pd-standard"},
             {"name": "b", "sizeGb": "100", "type": T + "pd-balanced", "users": []},
             {"name": "c", "sizeGb": "50", "type": T + "pd-balanced", "users": ["vm"]}]
    found = {f["id"]: f["monthly_usd"] for f in m.unattached_disks(disks, P)}
    assert found == {"a": 5.2, "b": 13.0}, "users がない・空のもの。種類ごとの単価で（gcloud は空の users を出さない）"
    addrs = [{"name": "x", "addressType": "EXTERNAL", "status": "RESERVED"},
             {"name": "y", "addressType": "INTERNAL", "status": "RESERVED"},
             {"name": "z", "addressType": "EXTERNAL", "status": "IN_USE"}]
    found = m.idle_addresses(addrs, P)
    assert ids(found) == ["x"] and found[0]["monthly_usd"] == 10.95, "外部で RESERVED のものだけ。0.015 × 730"


def test_2_古いスナップショット():
    m = mod()
    disks = [{"name": "d1"}]
    src = "https://www.googleapis.com/compute/v1/projects/p/zones/z/disks/"
    snaps = [{"name": "old-orphan", "sourceDisk": src + "gone", "storageBytes": str(10 * 1024 ** 3),
              "creationTimestamp": "2027-01-01T00:00:00.000-07:00"},
             {"name": "new-orphan", "sourceDisk": src + "gone", "storageBytes": "1", "creationTimestamp": "2027-11-01T00:00:00.000-07:00"},
             {"name": "old-alive", "sourceDisk": src + "d1", "storageBytes": "1", "creationTimestamp": "2027-01-01T00:00:00.000-07:00"}]
    found = m.orphan_snapshots(snaps, disks, "2027-11-20", 90, P)
    assert ids(found) == ["old-orphan"], "元のディスクがなく、90日より古いものだけ"
    assert found[0]["monthly_usd"] == 0.64, "費用は storageBytes（実際の保存量）から"


def test_3_サーバー():
    m = mod()
    inst = [{"name": "prod-idle", "env": "prod", "cpu_avg_14d": 1.0, "hourly_usd": 1},
            {"name": "dev-idle", "env": "dev", "cpu_avg_14d": 4.9, "hourly_usd": 0.1},
            {"name": "dev-busy", "env": "dev", "cpu_avg_14d": 30, "hourly_usd": 0.1}]
    found = m.idle_instances(inst, 5.0, P)
    assert ids(found) == ["dev-idle"] and found[0]["monthly_usd"] == 73.0, "本番は入れない。5% より低いものだけ"


def test_4_一覧から全部():
    m = mod()
    inv = json.loads((WORKSPACE / "gcp" / "15-cost" / "data" / "inventory.json").read_text(encoding="utf-8"))
    found = m.find_all(inv)
    assert found[0]["id"] == "ml-train-2", "大きい順に並べる"
    assert len(found) == 7, f"見つかるのは7件（{len(found)}件）"
    assert abs(sum(f["monthly_usd"] for f in found) - 873.96) < 0.01
