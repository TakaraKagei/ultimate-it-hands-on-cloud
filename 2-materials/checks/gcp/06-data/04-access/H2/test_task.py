"""CG01-DATA-004-H2 のチェック内容（権限の付け方と、承認済みビューの登録）。"""

import re

from helpers import read


def test_1_権限の付け方():
    g = "\n".join(l for l in read("grant.sh").splitlines() if not l.lstrip().startswith("#"))
    assert re.search(r"ON SCHEMA uitho_sakura_analytics TO '\$ANALYSTS'", g), "分析担当には、uitho_sakura_analytics の閲覧だけ"
    assert re.search(r"ON SCHEMA uitho_sakura_store TO '\$STORE_MANAGERS'", g), "店長には、uitho_sakura_store の閲覧だけ"
    assert not re.search(r"ON SCHEMA uitho_sakura\s+TO", g), "元のデータセット（uitho_sakura）の権限は、見る人に付けない"
    assert "dataViewer" in g and "dataEditor" not in g, "見る人には dataViewer（書き換えさせない）"
    assert "roles/bigquery.jobUser" in g, "クエリを流すには、プロジェクトの bigquery.jobUser も要る"


def test_2_承認済みビューの登録():
    g = "\n".join(l for l in read("grant.sh").splitlines() if not l.lstrip().startswith("#"))
    assert re.search(r"authorize_views\.py.*uitho_sakura\b", g) and "uitho_sakura_analytics.sales" in g \
        and "uitho_sakura_store.daily_summary" in g, "2つのビューを、元のデータセットに承認済みビューとして登録する"
    a = read("authorize_views.py")
    assert re.search(r'"view"\s*:\s*\{', a), "アクセスの一覧に {\"view\": {projectId, datasetId, tableId}} を足す"
    assert re.search(r"if\s+entry\s+not\s+in\s+access", a) or "not in access" in a, \
        "すでにあれば足さない（何回動かしても1回だけ）"


def test_3_片付け():
    c = read("cleanup.sh")
    assert "uitho_sakura_analytics" in c and "uitho_sakura_store" in c, "ビューのデータセット2つを消す"
    assert re.search(r"REVOKE|remove-iam-policy-binding", c), "付けた権限も外す"
