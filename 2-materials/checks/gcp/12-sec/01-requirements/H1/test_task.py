"""CG01-SEC-001-H1 のチェック内容（あおば内科クリニックのセキュリティ設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("security.yml")


def test_1_データの分類():
    c = {x.get("item"): x.get("class") for x in d().get("data") or []}
    assert c.get("症状のメモ") == "sensitive", "症状のメモは病歴にあたる（要配慮個人情報）。いちばん慎重に"
    assert c.get("保険証の写真") == "sensitive", "保険証の写真も、慎重に扱うデータ"
    assert "personal" in c.values() and "public" in c.values(), "ふつうの個人情報と、公開してよい情報も分けよう"


def test_2_脅威と責任():
    t = d().get("threats") or []
    assert len(t) >= 3 and all(x.get("controls") for x in t), "起きたら困ること3つと、それぞれの対策"
    s = d().get("shared_responsibility") or {}
    assert s.get("cloud") and s.get("clinic"), "クラウドが守るところと、クリニックが守るところを分けよう"
    assert any("公開" in x or "だれに" in x for x in s["clinic"]), "公開の設定や権限は、クリニック（使う側）の責任"


def test_3_暗号化と秘密の値():
    e = d().get("encryption") or {}
    assert e.get("at_rest") == "customer_managed_key" and e.get("in_transit") == "tls_only", "保存も通信も暗号化"
    k = e.get("key") or {}
    assert k.get("rotation") and k.get("admins") and k.get("users"), "鍵のローテーションと、管理する人・使うものを決めよう"
    assert not set(k["admins"]) & set(k["users"]), "鍵を管理する人と、鍵で復号できるものは分ける"
    s = d().get("secrets") or {}
    assert "db_password" in (s.get("items") or []) and s.get("rotation_days"), "データベースのパスワードを秘密の値として管理し、変える"


def test_4_権限と記録():
    a = d().get("access") or {}
    assert a.get("no_shared_users") and a.get("mfa_for_humans") and a.get("short_lived_credentials"), \
        "共有の利用者をやめ、人にはMFA、長く使う鍵をやめる"
    v = {r.get("name"): r for r in a.get("roles") or []}
    assert "患者さんのデータを見る" in (v.get("vendor") or {}).get("cannot", []), "委託先は、患者さんのデータを見なくても仕事ができる"
    assert a.get("offboarding"), "人が辞めたときに、何をするか（事務長の困りごと）"
    au = d().get("audit") or {}
    assert au.get("retention_days", 0) >= 365 and au.get("tamper_protection"), "記録は1年以上残し、書き換えから守る"
    assert len(d().get("detection") or []) >= 3, "すぐに知らせること（3つ以上）"
    assert d().get("not_doing"), "今回しないことと理由も書こう"
