"""C01-DATA-005-H2 のチェック内容（AWS：会員キーの表と、表ごとの IAM の権限）。"""

import json
import re

from helpers import TARGET, Terraform, read

HIDDEN = ("sales", "raw_sales", "secrets")


def policy():
    t = Terraform(TARGET / "infra")
    doc = t.data("aws_iam_policy_document").get("analyst")
    assert doc, "data \"aws_iam_policy_document\" \"analyst\" を書こう"
    return t, json.dumps(doc, ensure_ascii=False)


def test_1_会員キーの表():
    s = re.sub(r"--[^\n]*", "", read("sql/athena_pseudo.sql"))
    assert re.search(r"CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?uitho_sakura\.secrets", s, re.I) and "restricted/" in s, \
        "秘密の文字は、分析担当に見せない場所（restricted/）の表に"
    m = re.search(r"CREATE\s+TABLE\s+uitho_sakura\.sales_pseudo(.*)", s, re.I | re.S)
    assert m, "uitho_sakura.sales_pseudo を CTAS で作ろう"
    body = m.group(1)
    assert "curated/sales_pseudo/" in body, "保存先は curated/sales_pseudo/"
    assert re.search(r"sha256\s*\(\s*to_utf8\s*\(\s*k\.salt\s*\|\|", body, re.I) or re.search(r"sha256\(.*salt", body, re.I | re.S), \
        "会員キーは、秘密の文字を混ぜた sha256"
    no_hash = re.sub(r"sha256\s*\(.*?\)\s*\)", "", body, flags=re.I | re.S)
    sel = no_hash[:re.search(r"\bFROM\b", no_hash, re.I).start()]
    assert not re.search(r"member_id\s*(,|$)|AS\s+member_id\b", sel, re.M | re.I), "member_id そのものを列に出さない"


def allowed(t, pol):
    """ポリシーで許している表と、S3 の場所（locals の tables から作っていても読む）。"""
    loc = {}
    for item in t.blocks.get("locals", []):
        loc.update(item)
    tables = set(re.findall(r"table/(?:\$\{local\.database\}|uitho_sakura)/([A-Za-z_*]+)", pol))
    places = set(re.findall(r"(?:\$\{local\.bucket\}|uitho-sakura-lake-[^/\"]+)/([\w/.*-]+)", pol))
    if "keys(local.tables)" in pol:
        tables |= set((loc.get("tables") or {}).keys())
    if "values(local.tables)" in pol:
        places |= {v + "*" for v in (loc.get("tables") or {}).values()}
    return loc, tables, places


def test_2_見てよい表だけ():
    t, pol = policy()
    loc, tables, places = allowed(t, pol)
    assert "*" not in tables, "表を * で許さない。見てよい表だけ"
    for hidden in HIDDEN:
        assert hidden not in tables, f"{hidden} の表は、分析担当に見せない"
    assert "sales_pseudo" in tables, "sales_pseudo は見せる"


def test_3_ファイルの場所():
    t, pol = policy()
    assert '"*"' not in pol, "Resource に * を使わない"
    loc, tables, places = allowed(t, pol)
    for p in places:
        assert not p.startswith(("raw/sales", "raw/*", "restricted", "curated/sales/", "curated/*", "*")), \
            f"{p} は読ませない（届いたままの売上・秘密の文字・会員番号のある表）"
    assert "athena-results/*" in places, "クエリの結果の場所には、読み書きが要る"
    assert any(p.startswith("curated/sales_pseudo/") for p in places), "会員キーの表のファイル（curated/sales_pseudo/）は読める"


def test_4_ワークグループ():
    t, pol = policy()
    wgs = re.findall(r"workgroup/([\w${}.-]+)", pol)
    assert wgs and all("etl" not in w for w in wgs), "分析担当は analysts のワークグループだけ（etl は強制していない）"
    loc = str(t.blocks.get("locals", ""))
    assert "uitho-sakura-analysts" in loc or "uitho-sakura-analysts" in pol, "ワークグループは uitho-sakura-analysts"
