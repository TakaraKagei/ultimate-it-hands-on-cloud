"""CA01-TIER-001-H1 のチェック内容（サーバーの台数と、月の費用の見積もり）。"""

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
    f = cap().instances_per_az
    # 使ってよい能力 = 1000 × 0.6 = 600。山 2400
    assert f(2400, 1000, 0.6, 2) == 4, "2ゾーンで1つ止まると、残り1ゾーンで 2400 を受ける：ceil(2400/600) = 4台ずつ"
    assert f(2400, 1000, 0.6, 3) == 2, "3ゾーンなら残り2ゾーンで受ける：ceil(2400/(2×600)) = 2台ずつ"
    assert f(2400, 1000, 0.6, 2, survive_az_loss=False) == 2, "ゾーンの停止を考えないなら、2ゾーン全部で受ける"
    assert f(10, 1000, 0.6, 2) == 1, "少なくても、1つのゾーンに1台は置く"
    with pytest.raises(ValueError):
        f(2400, 1000, 0.6, 1)


def test_3_外への道の費用():
    f = cap().nat_hours
    p = pricing()
    assert f("zonal_single", 2, p) == pytest.approx(0.062)
    assert f("regional", 3, p) == pytest.approx(0.062 * 3), "リージョナル NAT は、広がったゾーンの数だけかかる"
    assert f("endpoints", 2, p) == pytest.approx(0.014 * 4 * 2), "インターフェース型は、4つ × ゾーンの数"


def test_4_月の費用():
    m = cap().monthly_usd(4, 2, "regional", True, pricing())
    assert set(m) >= {"ec2", "alb", "rds", "network"}, "ec2・alb・rds・network の項目を返そう"
    assert m["ec2"] == pytest.approx(0.0108 * 4 * 730)
    assert m["rds"] == pytest.approx(0.050 * 730), "Multi-AZ の単価を使おう"
    single = cap().monthly_usd(4, 2, "regional", False, pricing())
    assert single["rds"] == pytest.approx(0.025 * 730)


def test_5_本物の資料で見積もる():
    rows = cap().load_requests(str(TARGET / "requests.csv"))
    assert len(rows) == 28 * 24, "requests.csv は4週間分（672行）"
    load_test = yaml.safe_load((TARGET / "load_test.yml").read_text(encoding="utf-8"))
    peak = cap().peak_rpm(rows)
    two = cap().instances_per_az(peak, load_test["capacity_rpm"], load_test["target_utilization"], 2) * 2
    three = cap().instances_per_az(peak, load_test["capacity_rpm"], load_test["target_utilization"], 3) * 3
    assert three <= two, "3ゾーンのほうが、合計の台数は同じか少なくなるはず（判断の材料にしよう）"
