"""C01-DATA-005-H1 のチェック内容（BigQuery の承認済みビューと権限）。"""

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


def test_3_権限の付け方():
    g = "\n".join(l for l in read("grant_gcp.sh").splitlines() if not l.lstrip().startswith("#"))
    assert re.search(r"ON SCHEMA uitho_sakura_analytics TO '\$ANALYSTS'", g), "分析担当には、uitho_sakura_analytics の閲覧だけ"
    assert re.search(r"ON SCHEMA uitho_sakura_store TO '\$STORE_MANAGERS'", g), "店長には、uitho_sakura_store の閲覧だけ"
    assert not re.search(r"ON SCHEMA uitho_sakura\s+TO", g), "元のデータセット（uitho_sakura）の権限は、見る人に付けない"
    assert "dataViewer" in g and "dataEditor" not in g, "見る人には dataViewer（書き換えさせない）"
    assert "roles/bigquery.jobUser" in g, "クエリを流すには、プロジェクトの bigquery.jobUser も要る"


def test_4_承認済みビューの登録():
    g = "\n".join(l for l in read("grant_gcp.sh").splitlines() if not l.lstrip().startswith("#"))
    assert re.search(r"authorize_views\.py.*uitho_sakura\b", g) and "uitho_sakura_analytics.sales" in g \
        and "uitho_sakura_store.daily_summary" in g, "2つのビューを、元のデータセットに承認済みビューとして登録する"
    a = read("authorize_views.py")
    assert re.search(r'"view"\s*:\s*\{', a), "アクセスの一覧に {\"view\": {projectId, datasetId, tableId}} を足す"
    assert re.search(r"if\s+entry\s+not\s+in\s+access", a) or "not in access" in a, \
        "すでにあれば足さない（何回動かしても1回だけ）"
