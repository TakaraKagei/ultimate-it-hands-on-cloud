"""CG01-DATA-004-H1 のチェック内容（承認済みビューにするビューと、元のデータセットの表）。"""

import re

from helpers import read


def sql(name):
    return re.sub(r"--[^\n]*", "", read(f"sql/{name}"))


def view(text, name):
    m = re.search(rf"CREATE\s+(OR\s+REPLACE\s+)?VIEW\s+{re.escape(name)}\s+AS(.*?)(;|\Z)", text, re.I | re.S)
    assert m, f"ビュー {name} を作ろう（CREATE OR REPLACE VIEW {name} AS …）"
    return m.group(2)


def test_1_分析担当のビュー():
    v = view(sql("bq_views.sql"), "uitho_sakura_analytics.sales")
    select = v[:re.search(r"\bFROM\s+uitho_sakura\.sales\b", v, re.I).start()] if re.search(r"\bFROM\s+uitho_sakura\.sales\b", v, re.I) else ""
    assert select, "uitho_sakura.sales から読むビューにしよう"
    assert "SELECT *" not in select.upper().replace("\n", " "), "SELECT * にしない（会員番号まで見える）"
    no_hash = re.sub(r"SHA256\s*\(.*?\)\s*\)", "", select, flags=re.I | re.S)
    no_hash = re.sub(r"member_id\s+IS\s+(NOT\s+)?NULL", "", no_hash, flags=re.I)  # NULL かどうかを見るだけなら出ない
    assert not re.search(r"\bmember_id\b", no_hash), "会員番号（member_id）そのものを出さない。ハッシュの中だけで使う"
    assert re.search(r"SHA256\s*\(\s*CONCAT\s*\(", select, re.I) and "salt" in select, \
        "会員キーは、秘密の文字（salt）を混ぜた SHA256。混ぜないと、会員番号を総当たりで戻せる"
    assert re.search(r"AS\s+member_key", select, re.I), "列の名前は member_key"


def test_2_店長のビュー():
    v = view(sql("bq_views.sql"), "uitho_sakura_store.daily_summary")
    assert re.search(r"uitho_sakura\.store_managers", v), "だれがどの店かは、対応表（uitho_sakura.store_managers）で決める"
    assert re.search(r"SESSION_USER\s*\(\s*\)", v, re.I), "クエリを流した人（SESSION_USER()）で絞る"
    t = sql("bq_tables.sql")
    assert re.search(r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+uitho_sakura\.store_managers", t, re.I), "対応表は、元のデータセットに置く"
    assert re.search(r"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+uitho_sakura\.secrets", t, re.I), "秘密の文字も、元のデータセットに置く"
