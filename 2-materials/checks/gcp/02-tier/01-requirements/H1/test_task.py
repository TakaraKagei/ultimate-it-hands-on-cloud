"""CG01-TIER-001-H1 のチェック内容（VM の台数と、月の費用の見積もり）。"""

import tempfile
from pathlib import Path

import pytest
import yaml

from helpers import TARGET, load


def cap():
    return load("capacity")


def pricing():
    return yaml.safe_load((TARGET / "pricing.yml").read_text(encoding="utf-8"))


def test_1_CSVを読んで山を見つける():
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "r.csv"
        p.write_text("date,hour,rpm\n2026-12-05,17,1900\n2026-12-05,18,2600\n", encoding="utf-8")
        rows = cap().load_requests(str(p))
    assert list(rows) == [("2026-12-05", 17, 1900), ("2026-12-05", 18, 2600)], "load_requests は (日付, 時の整数, rpm の整数) のリストを返そう"
    assert cap().peak_rpm(rows) == 2600


def test_2_ゾーンが止まっても山を受けられる台数():
    f = cap().instances_per_zone
    # 使ってよい能力 = 1000 × 0.6 = 600。山 2400
    assert f(2400, 1000, 0.6, 2) == 4, "2ゾーンで1つ止まると、残り1ゾーンで 2400 を受ける：ceil(2400/600) = 4台ずつ"
    assert f(2400, 1000, 0.6, 3) == 2, "3ゾーンなら残り2ゾーンで受ける：ceil(2400/(2×600)) = 2台ずつ"
    assert f(2400, 1000, 0.6, 2, survive_zone_loss=False) == 2, "ゾーンの停止を考えないなら、2ゾーン全部で受ける"
    assert f(10, 1000, 0.6, 2) == 1, "少なくても、1つのゾーンに1台は置く"
    with pytest.raises(ValueError):
        f(2400, 1000, 0.6, 1)


def test_3_VMと外への道の費用():
    p = pricing()
    assert cap().vm_hour("e2-small", p) == pytest.approx(0.5 * 0.02802642 + 2 * 0.00373911), \
        "e2-small は vCPU 0.5 と メモリー 2GiB で数える"
    f = cap().egress_hours
    assert f("cloud_nat", 4, p) == pytest.approx(0.0014 * 4 + 0.005), "Cloud NAT は VM の台数ぶんと、NAT の外部 IP 1つ"
    assert f("cloud_nat", 40, p) == pytest.approx(0.0014 * 32 + 0.005), "VM が32台を超えたら、32台ぶんで頭打ち"
    assert f("external_ip", 3, p) == pytest.approx(0.005 * 3)
    assert f("pga_only", 3, p) == 0


def test_4_月の費用():
    m = cap().monthly_usd(3, "cloud_nat", True, pricing())
    assert set(m) >= {"compute", "lb", "cloud_sql", "network"}, "compute・lb・cloud_sql・network の項目を返そう"
    assert m["lb"] == pytest.approx(0.025 * 730)
    assert m["cloud_sql"] == pytest.approx((0.1074 + 3.75 * 0.0182) * 730), "高可用性（regional）の単価を使おう"
    zonal = cap().monthly_usd(3, "cloud_nat", False, pricing())
    assert zonal["cloud_sql"] == pytest.approx((0.0537 + 3.75 * 0.0091) * 730)


def test_5_本物の資料で見積もる():
    rows = cap().load_requests(str(TARGET / "requests.csv"))
    assert len(rows) == 28 * 24, "requests.csv は4週間分（672行）"
    load_test = yaml.safe_load((TARGET / "load_test.yml").read_text(encoding="utf-8"))
    peak = cap().peak_rpm(rows)
    two = cap().instances_per_zone(peak, load_test["capacity_rpm"], load_test["target_utilization"], 2) * 2
    three = cap().instances_per_zone(peak, load_test["capacity_rpm"], load_test["target_utilization"], 3) * 3
    assert three <= two, "3ゾーンのほうが、合計の台数は同じか少なくなるはず（判断の材料にしよう）"
