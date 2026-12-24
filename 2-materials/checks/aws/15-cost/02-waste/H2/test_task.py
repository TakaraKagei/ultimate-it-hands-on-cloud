"""CA01-COST-002-H2 のチェック内容（使っていないリソースを見つける）。"""

import json

from helpers import WORKSPACE, load

P = {"gp2_gb_month": 0.12, "gp3_gb_month": 0.096, "snapshot_gb_month": 0.05, "idle_ip_hour": 0.005, "hours_per_month": 730}


def mod():
    return load("waste")


def ids(found):
    return sorted(f["id"] for f in found)


def test_1_ボリュームとIPアドレス():
    m = mod()
    vols = [{"VolumeId": "a", "Size": 100, "VolumeType": "gp2", "State": "available", "Attachments": []},
            {"VolumeId": "b", "Size": 50, "VolumeType": "gp3", "State": "in-use", "Attachments": [{"InstanceId": "i"}]}]
    found = m.unattached_volumes(vols, P)
    assert ids(found) == ["a"] and found[0]["monthly_usd"] == 12.0, "available のものだけ。100GB × 0.12"
    addrs = [{"AllocationId": "x"}, {"AllocationId": "y", "AssociationId": "z"}]
    found = m.idle_addresses(addrs, P)
    assert ids(found) == ["x"] and found[0]["monthly_usd"] == 3.65, "AssociationId のないものだけ。0.005 × 730"


def test_2_古いスナップショット():
    m = mod()
    vols = [{"VolumeId": "v1"}]
    snaps = [{"SnapshotId": "old-orphan", "VolumeId": "gone", "VolumeSize": 10, "StartTime": "2027-01-01T00:00:00Z"},
             {"SnapshotId": "new-orphan", "VolumeId": "gone", "VolumeSize": 10, "StartTime": "2027-11-01T00:00:00Z"},
             {"SnapshotId": "old-alive", "VolumeId": "v1", "VolumeSize": 10, "StartTime": "2027-01-01T00:00:00Z"}]
    found = m.orphan_snapshots(snaps, vols, "2027-11-20", 90, P)
    assert ids(found) == ["old-orphan"], "元のボリュームがなく、90日より古いものだけ"
    assert found[0]["monthly_usd"] == 0.5


def test_3_gp3とサーバー():
    m = mod()
    vols = [{"VolumeId": "p", "Size": 300, "VolumeType": "gp2", "State": "in-use", "Attachments": [{}]},
            {"VolumeId": "q", "Size": 300, "VolumeType": "gp2", "State": "available", "Attachments": []}]
    found = m.gp2_to_gp3(vols, P)
    assert ids(found) == ["p"] and found[0]["monthly_usd"] == 7.2, "使っている gp2 だけ。300 ×（0.12 − 0.096）"
    inst = [{"InstanceId": "prod-idle", "env": "prod", "cpu_avg_14d": 1.0, "hourly_usd": 1},
            {"InstanceId": "dev-idle", "env": "dev", "cpu_avg_14d": 4.9, "hourly_usd": 0.1},
            {"InstanceId": "dev-busy", "env": "dev", "cpu_avg_14d": 30, "hourly_usd": 0.1}]
    found = m.idle_instances(inst, 5.0, P)
    assert ids(found) == ["dev-idle"] and found[0]["monthly_usd"] == 73.0, "本番は入れない。5% より低いものだけ"


def test_4_一覧から全部():
    m = mod()
    inv = json.loads((WORKSPACE / "aws" / "15-cost" / "data" / "inventory.json").read_text(encoding="utf-8"))
    found = m.find_all(inv)
    assert found[0]["id"] == "i-0d4ml00dev000002", "大きい順に並べる"
    assert len(found) == 8, f"見つかるのは8件（{len(found)}件）"
    assert abs(sum(f["monthly_usd"] for f in found) - 865.66) < 0.01
