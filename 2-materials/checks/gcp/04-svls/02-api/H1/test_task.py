"""CG01-SVLS-002-H1 のチェック内容（Firestore で、定員を枠に分けて守る関数）。"""

import re

from helpers import read

NAME = "src/main.py"


def src():
    return read(NAME)


def func(name):
    m = re.search(rf"\ndef {name}\(.*?(?=\n(?:@|def |class )|\Z)", src(), re.S)
    assert m, f"{name} という関数を書こう"
    return m.group(0)


def test_1_ログインはアプリの中で確かめる():
    s = src()
    assert "verify_id_token" in s, "Identity Platform の ID トークンを、firebase_admin の auth.verify_id_token で確かめよう"
    assert re.search(r"\[\s*[\"']uid[\"']\s*\]|\.get\(\s*[\"']uid", s), "会員はトークンの uid から取ろう（本文の値は使わない）"
    assert "401" in s, "トークンがない・正しくないときは 401"
    assert re.search(r"^db\s*=\s*firestore\.Client\(", s, re.M), "Firestore のクライアントは、モジュールの読み込み時に1回だけ作ろう（リクエストごとに作らない）"


def test_2_申し込みはトランザクションで():
    s = src()
    m = re.search(r"((?:@[^\n]+\n)*)def (\w+)\([^)]*\):(?:(?!\ndef |\n@).)*Increment\(-1\)", s, re.S)
    assert m, "枠の remaining を firestore.Increment(-1) で減らす関数を書こう"
    assert "@firestore.transactional" in m.group(1), \
        f"{m.group(2)} に @firestore.transactional を付け、読む・確かめる・書くを1つのトランザクションにしよう"
    body = m.group(0)
    assert re.search(r"\.get\(\s*transaction\s*=", body), "トランザクションの中で、申し込みと枠を読もう（get(transaction=tx)）"
    assert re.search(r"remaining[\"']?\)?\s*<=\s*0|remaining[\"']?\]?\s*<\s*1", body), "枠の remaining が0なら、その枠には入れない"
    assert "Increment(-1)" in body, "枠の remaining は firestore.Increment(-1) で減らそう"
    assert re.search(r"\.create\(", body) or "exists" in body, "申し込みは、まだないときだけ作ろう（create か、exists を確かめる）"


def test_3_定員は枠に分けて持つ():
    s = src()
    assert re.search(r"[\"']remaining[\"']\s*,\s*[\"']>[\"']\s*,\s*0", s), "空きのある枠を、remaining > 0 で探そう"
    assert "random" in s, "空きのある枠から、ランダムに1つ選ぼう（みんなが同じ枠に集まらない）"
    assert re.search(r"for .* in range\(", func("apply")), "選んだ枠が埋まっていたら、別の枠でもう一度試そう"


def test_4_残り枠は集計クエリで():
    body = func("slots")
    assert re.search(r"\.sum\(|\.count\(", body), \
        "残り枠は、集計クエリ（sum）で数えよう。ドキュメントを全部読むと、読み取りの料金が枠の数だけかかる"
    assert "entries" not in body, "残り枠のために、申し込みを全部数えない"


def test_5_混んだときと個人情報():
    s = src()
    assert "Aborted" in s and "503" in s, "トランザクションがぶつかって確定できないとき（Aborted など）は、503 で、送り直してもらおう"
    assert re.search(r"except\s*\([^)]*Aborted[^)]*ValueError|except\s*\([^)]*ValueError[^)]*Aborted", s), \
        "決められた回数やり直しても確定できないと、ライブラリは ValueError を出す。これも 503 にしよう"
    assert not re.search(r"log\.\w+\([^)]*(birthday|emergency|name\b)", s), "ログに氏名・生年月日・連絡先を出さない"
    req = read("src/requirements.txt")
    for pkg in ("functions-framework", "firebase-admin", "google-cloud-firestore"):
        assert re.search(rf"^{pkg}==\d", req, re.M), f"requirements.txt に {pkg}==バージョン を書こう（固定する）"
