"""CA01-ML-004-H1 のチェック内容（モデルを見張る monitor.py）。"""

import csv
import tempfile
from datetime import date, timedelta
from pathlib import Path

from helpers import WORKSPACE, load

DATA = Path(WORKSPACE) / "aws/08-ml/data"


def m():
    return load("monitor")


def write(header, rows):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
    w = csv.writer(f)
    w.writerow(header)
    w.writerows(rows)
    f.close()
    return f.name


def make(days, pred_of, qty=100, base=100):
    """S01 だけの、days 日分の予測の記録と実際の数。pred_of(i) が i 日目の予測。"""
    start = date(2026, 1, 1)
    p, a = [], []
    for i in range(days):
        d = (start + timedelta(i)).isoformat()
        p.append([d, "S01", "hot", pred_of(i), base])
        a.append([d, "S01", "hot", qty, 5, 0, 0])
    return (write(["date", "store_id", "item", "prediction", "baseline"], p),
            write(["date", "store_id", "item", "qty", "temp_max", "rain_mm", "is_holiday"], a))


def test_1_計算():
    x = m()
    assert x.wape([10, 10], [12, 8]) == 20.0, "WAPE = 誤差の絶対値の合計 ÷ 実際の合計 × 100"
    assert x.bias([10, 10], [12, 10]) == 10.0, "偏り = 予測の合計 ÷ 実際の合計 − 1（%）"
    assert x.bias([10, 10], [9, 9]) == -10.0, "少なめならマイナス"


def test_2_満週だけで判断する():
    p, a = make(10, lambda i: 100)
    r = m().report(p, a, "2026-01-01")
    assert [w["week"] for w in r["weeks"]] == [1], "7日そろわない最後の週は、判断に使わない"


def test_3_2週続いた偏りを知らせる():
    p, a = make(14, lambda i: 110)
    r = m().report(p, a, "2026-01-01")
    kinds = [x for x in r["alerts"] if x.get("kind") == "store_bias"]
    assert kinds and kinds[0]["store"] == "S01" and kinds[0]["weeks"] == [1, 2],         "+10% が2週続いたら、店の偏りとして知らせよう"
    assert r["retrain"] is True
    p, a = make(14, lambda i: 110 if i < 7 else 92)
    r = m().report(p, a, "2026-01-01")
    assert not [x for x in r["alerts"] if x.get("kind") == "store_bias"],         "向きが入れ替わる外れ（+10%、−8%）は、偏りではない"


def test_4_ベースラインより悪い週():
    p, a = make(7, lambda i: 130, base=110)
    r = m().report(p, a, "2026-01-01")
    assert [x for x in r["alerts"] if x.get("kind") == "worse_than_baseline"],         "モデルの WAPE がベースラインより悪い週を知らせよう"


def test_5_休みの日は数えない():
    p, a = make(14, lambda i: 100)
    rows = list(csv.reader(open(a)))
    rows[3][3] = "0"          # 3日目は休み（その店の全商品が0）
    a2 = write(rows[0], rows[1:])
    r = m().report(p, a2, "2026-01-01")
    assert r["weeks"][0]["bias_by_store"]["S01"] == 0.0, "休みの日は、予測も実際も数えない"


def test_6_1月の本物のデータ():
    r = m().report(str(DATA / "predictions_2026_01.csv"), str(DATA / "new_2026_01.csv"), "2026-01-01")
    assert len(r["weeks"]) == 4, "1月1日から7日ずつ、満週は4つ"
    assert abs(r["weeks"][0]["wape_model"] - 15.4) < 0.3, "1週目のモデルの WAPE は約15.4%"
    stores = {x["store"] for x in r["alerts"] if x.get("kind") == "store_bias"}
    assert stores == {"S03"}, "多めに外れ続けている店はどこ？（ほかの店は知らせない）"
    assert not [x for x in r["alerts"] if x.get("kind") == "worse_than_baseline"],         "1月は、どの週もモデルがベースラインに勝っている"
