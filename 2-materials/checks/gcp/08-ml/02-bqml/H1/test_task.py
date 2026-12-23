"""CG01-ML-002-H1 のチェック内容（BigQuery ML の SQL）。クラウドにはつながず、SQL を読み取って確かめる。"""

import re

from helpers import read


def sql(name):
    text = read(f"sql/{name}")
    text = re.sub(r"--[^\n]*", "", text)  # コメントを除く
    return re.sub(r"\s+", " ", text).upper()


def test_1_休みの日を除き最後の28日を取っておく():
    s = sql("01_views.sql")
    assert "SALES_OPEN" in s and re.search(r"HAVING SUM\(QTY\) > 0", s), \
        "sales_open：その店の全商品が0の日を除こう（GROUP BY date, store_id と HAVING）"
    assert re.search(r"DATE <= '2025-12-03'", s), "train：学習は 2025-12-03 まで。最後の28日を取っておく"


def test_2_時系列のモデル():
    s = sql("02_arima.sql")
    assert "MODEL_TYPE = 'ARIMA_PLUS'" in s
    assert re.search(r"TIME_SERIES_ID_COL = \[ ?'STORE_ID', ?'ITEM' ?\]", s), \
        "time_series_id_col で、店・商品ごとの15本を1つの文で学習しよう"
    assert "HOLIDAY_REGION = 'JP'" in s, "日本の祝日を使おう（holiday_region）"
    assert "FROM UITHO_KOMOREBI.TRAIN" in s, "学習は train ビューから（最後の28日を入れない）"


def test_3_ベースラインと同じ行で比べる():
    s = sql("03_eval.sql")
    assert "ML.FORECAST" in s and "28 AS HORIZON" in s
    assert re.search(r"INTERVAL 7 DAY", s), "ベースライン（7日前の数）も同じ行で計算しよう"
    assert re.search(r"SUM\(ABS\(.*\)\) / SUM\(", s), "WAPE は、外れの絶対値の合計 ÷ 実際の合計"
    assert "2025-12-10" in s, "1〜7日先（12-04〜12-10）と、それより先を分けて見よう"


def test_4_気温と雨を使うモデル():
    s = sql("04_xreg.sql")
    assert "ARIMA_PLUS_XREG" in s
    for col in ("TEMP_MAX", "RAIN_MM"):
        assert col in s, f"{col.lower()} も学習に入れよう"
    e = sql("05_eval_xreg.sql")
    assert e.count("ML.FORECAST") == 1 and re.search(r"ML.FORECAST\( ?MODEL UITHO_KOMOREBI.ARIMA_XREG, ?STRUCT\(28 AS HORIZON\), ?\(SELECT", e), \
        "XREG の予測では、予測したい日の気温・雨を、3つめの引数（SELECT）で渡そう"
