"""CA01-DATA-002-H2 のチェック内容（CSV から Iceberg の表を作る CTAS）。"""

import re

from helpers import read


def sql():
    return re.sub(r"--[^\n]*", "", read("sql/01_curate_sales.sql"))


def test_1_Iceberg_の表():
    s = sql()
    assert re.search(r"CREATE\s+TABLE\s+uitho_sakura\.sales\s+WITH", s, re.I), "CREATE TABLE uitho_sakura.sales WITH (…) AS SELECT"
    assert re.search(r"table_type\s*=\s*'ICEBERG'", s, re.I), "Iceberg にすると、あとで日ごとに消して入れ直せる"
    assert re.search(r"format\s*=\s*'PARQUET'", s, re.I), "Parquet で保存する"
    assert re.search(r"location\s*=\s*'s3://\$\{bucket\}/curated/sales/'", s), "保存先は curated/sales/"


def test_2_月ごとに区切る():
    s = sql()
    assert re.search(r"partitioning\s*=\s*ARRAY\s*\[\s*'month\(sale_date\)'\s*\]", s, re.I), \
        "partitioning = ARRAY['month(sale_date)']。日ごとだと100の制限を超え、ファイルも小さすぎる"


def test_3_時刻と日付():
    s = sql()
    assert re.search(r"date_parse\s*\(\s*substr\s*\(\s*sold_at\s*,\s*1\s*,\s*19\s*\)", s, re.I), \
        "日本時間のまま読む：date_parse(substr(sold_at, 1, 19), …)"
    assert "from_iso8601_timestamp" not in s, "from_iso8601_timestamp を CAST すると、UTC の時刻になる（試して確かめた）"
    assert re.search(r"CAST\s*\(\s*dt\s+AS\s+date\s*\)\s+AS\s+sale_date", s, re.I), "営業日は dt から：CAST(dt AS date) AS sale_date"
    assert re.search(r"NULLIF\s*\(\s*member_id\s*,\s*''\s*\)", s, re.I), "空の会員番号は NULL に"


def test_4_読む範囲と作り直し():
    s = sql()
    assert re.search(r"WHERE\s+dt\s+BETWEEN", s, re.I), "raw_sales の dt の範囲を書く（パーティション射影の範囲を全部読まない）"
    assert not re.search(r"SELECT\s+\*", s, re.I), "列を並べて書こう"
    d = re.sub(r"--[^\n]*", "", read("sql/00_drop_sales.sql"))
    assert re.search(r"DROP\s+TABLE\s+IF\s+EXISTS\s+uitho_sakura\.sales", d, re.I), "作り直すための DROP TABLE IF EXISTS"
