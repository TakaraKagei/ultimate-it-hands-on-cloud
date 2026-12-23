"""CA01-DATA-004-H1 のチェック内容（会員キーの表）。"""

import re

from helpers import read


def sql():
    return re.sub(r"--[^\n]*", "", read("sql/athena_pseudo.sql"))


def body():
    m = re.search(r"CREATE\s+TABLE\s+uitho_sakura\.sales_pseudo(.*)", sql(), re.I | re.S)
    assert m, "uitho_sakura.sales_pseudo を CTAS で作ろう"
    return m.group(1)


def test_1_秘密の文字は見せない場所に():
    s = sql()
    assert re.search(r"CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?uitho_sakura\.secrets", s, re.I) and "restricted/" in s, \
        "秘密の文字は、分析担当に見せない場所（restricted/）の表に"


def test_2_会員キーの表():
    b = body()
    assert "curated/sales_pseudo/" in b, "保存先は curated/sales_pseudo/"
    assert re.search(r"sha256\s*\(\s*to_utf8\s*\(\s*k\.salt\s*\|\|", b, re.I) or re.search(r"sha256\(.*salt", b, re.I | re.S), \
        "会員キーは、秘密の文字を混ぜた sha256。混ぜないと、会員番号を総当たりで戻せる"


def test_3_会員番号を出さない():
    no_hash = re.sub(r"sha256\s*\(.*?\)\s*\)", "", body(), flags=re.I | re.S)
    sel = no_hash[:re.search(r"\bFROM\b", no_hash, re.I).start()]
    assert not re.search(r"member_id\s*(,|$)|AS\s+member_id\b", sel, re.M | re.I), "member_id そのものを列に出さない"
    assert re.search(r"AS\s+member_key", body(), re.I), "列の名前は member_key"
