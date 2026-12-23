"""CG01-ML-001-H2 のチェック内容（ベースラインの誤差を測る）。"""

import csv
import tempfile
from datetime import date, timedelta
from pathlib import Path

from helpers import WORKSPACE, load


def b():
    return load("baseline")


def test_1_WAPEの計算():
    m = b()
    assert abs(m.wape([10, 10], [12, 8]) - 20.0) < 1e-9, "WAPE = 誤差の絶対値の合計 ÷ 実際の合計 × 100"
    assert abs(m.wape([1, 99], [3, 99]) - 2.0) < 1e-9, "数の小さい日の外れは、全体では小さく効く"
    assert m.wape([0, 0], [1, 2]) is None, "実際の合計が0なら None（0で割らない）"


def write(rows):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
    w = csv.writer(f)
    w.writerow(["date", "store_id", "item", "qty", "temp_max", "rain_mm", "is_holiday"])
    w.writerows(rows)
    f.close()
    return f.name


def test_2_先週の同じ曜日で予測する():
    start = date(2025, 1, 1)
    rows = []
    for i in range(14):
        d = (start + timedelta(i)).isoformat()
        rows.append([d, "S01", "hot", 10 if i < 7 else 15, 5, 0, 0])
    r = b().evaluate(write(rows), test_days=7)
    assert r["rows"] == 7, "最後の7日だけを数えよう"
    assert abs(r["overall"] - 33.3) < 0.1, "実際15・予測10なら WAPE は約33.3%"


def test_3_休みの日は数えない():
    start = date(2025, 1, 1)
    rows = []
    for i in range(14):
        d = (start + timedelta(i)).isoformat()
        closed = i == 12
        for item in ("hot", "food"):
            rows.append([d, "S01", item, 0 if closed else 10, 5, 0, 0])
    r = b().evaluate(write(rows), test_days=7)
    assert r["rows"] == 12, "休みの日（その店の全商品が0）は、評価に入れない"
    assert r["overall"] == 0.0


def test_4_本物のデータで測る():
    path = Path(WORKSPACE) / "gcp/08-ml/data/sales_daily.csv"
    if not path.exists():
        return
    r = b().evaluate(str(path))
    assert r["test_start"] == "2025-12-04", "最後の28日は 2025-12-04 から"
    assert abs(r["overall"] - 19.8) < 0.5, f"全体の WAPE が {r['overall']}%。休みの日の扱いと、7日前の数を確かめよう"
    assert r["by_item"]["iced"] > r["by_item"]["hot"], "冬の冷たいコーヒーは数が小さく、外れやすい"
