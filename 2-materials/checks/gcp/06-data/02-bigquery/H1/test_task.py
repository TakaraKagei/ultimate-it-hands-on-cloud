"""CG01-DATA-002-H1 のチェック内容（BigQuery の外部テーブルと分析用の表）。"""

import re

from helpers import read


def sql(name):
    text = read(f"sql/{name}")
    return re.sub(r"--[^\n]*", "", text)  # コメントは見ない


def test_1_外部テーブル():
    s = sql("01_raw_external.sql")
    assert re.search(r"CREATE\s+(OR\s+REPLACE\s+)?EXTERNAL\s+TABLE\s+uitho_sakura\.raw_sales", s, re.I), \
        "届いたままの CSV は、外部テーブル（uitho_sakura.raw_sales）で読む。データは移さない"
    assert re.search(r"WITH\s+PARTITION\s+COLUMNS\s*\(\s*dt\s+DATE\s*\)", s, re.I), "パスの dt=... を列 dt（DATE）として使う"
    assert "hive_partition_uri_prefix" in s and re.search(r"skip_leading_rows\s*=\s*1", s), \
        "hive_partition_uri_prefix と、見出しの1行を飛ばす skip_leading_rows = 1"
    assert re.search(r"require_hive_partition_filter\s*=\s*TRUE", s, re.I), "外部テーブルも、dt の条件を必須に"


def test_2_分析用の表の区切り():
    s = sql("02_sales.sql")
    assert re.search(r"PARTITION\s+BY\s+sale_date\b", s, re.I), "営業日（sale_date）で区切る。TIMESTAMP で区切ると UTC の日付になる"
    assert re.search(r"CLUSTER\s+BY\s+store_id", s, re.I), "よく絞り込む店（store_id）から並べる（CLUSTER BY）"
    assert re.search(r"require_partition_filter\s*=\s*TRUE", s, re.I), "日付の条件がないクエリを断る"


def test_3_型と変換():
    s = sql("02_sales.sql")
    assert re.search(r"sold_at\s+TIMESTAMP", s, re.I), "sold_at は TIMESTAMP（時刻そのもの）"
    assert re.search(r"sale_date\s+DATE", s, re.I), "sale_date は DATE"
    assert re.search(r"TIMESTAMP\s*\(\s*sold_at\s*\)", s, re.I), "+09:00 付きの文字を TIMESTAMP(sold_at) で読む"
    assert re.search(r"NULLIF\s*\(\s*member_id\s*,\s*''\s*\)", s, re.I), "空の会員番号は NULL に（数えるときに困らない）"


def test_4_入れる範囲():
    s = sql("02_sales.sql")
    m = re.search(r"FROM\s+uitho_sakura\.raw_sales(.*)", s, re.I | re.S)
    assert m and re.search(r"WHERE\s+dt\b", m.group(1), re.I), "raw_sales から読むときは、dt の範囲を書く（必須にしてある）"
    assert not re.search(r"SELECT\s+\*", s, re.I), "列を並べて書こう（SELECT * にしない。型と順番を自分で決める）"
