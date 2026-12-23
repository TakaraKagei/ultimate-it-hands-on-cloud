"""CG01-SVLS-001-H1 のチェック内容（エントリー受付の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_使った分だけのサービスを選ぶ():
    p = d().get("platform") or {}
    assert p.get("compute") == "cloud_run_functions", "Cloud Run functions（R5・R7：ふだんはほぼ0円、サーバーの面倒もない）"
    assert str(p.get("data", "")).startswith("firestore"), "データは Firestore"
    assert p.get("auth") == "identity_platform", "メールでの会員登録とログインは Identity Platform"
    assert p.get("rejected") and all(r.get("reason") for r in p["rejected"]), "採らなかった案を、理由と一緒に書こう"


def test_2_ドキュメントは使い方から決める():
    d_ = d()
    assert len(d_.get("access_patterns") or []) >= 4, "使い方（申し込む・自分の申し込みを見る・取り消す・残り枠を見る）を、先に並べよう"
    docs = d_.get("documents") or {}
    entry, shard = docs.get("entry") or {}, docs.get("shard") or {}
    assert "uid" in str(entry.get("path")), "申し込みのドキュメントIDを会員の uid にして、1人1件を、IDそのもので守ろう（R2）"
    assert "race" in str(entry.get("path")), "どの大会の申し込みかも、パスに入れよう"
    assert "remaining" in (shard.get("fields") or []), "枠のドキュメントに、残り（remaining）を持たせよう"
    assert docs.get("ttl_field"), "大会後90日で消すために、TTL の項目を決めよう（R6）"


def test_3_定員と二重をトランザクションで守る():
    w = d().get("entry_write") or {}
    assert w.get("method") == "firestore_transaction", \
        "申し込みと枠の更新を、1つのトランザクションで。去年は「数えてから書く」の間に、ほかの人が割り込んだ"
    c = w.get("conditions") or {}
    assert "remaining" in str(c.get("shard")) and ">" in str(c.get("shard")), "枠は remaining > 0 のときだけ減らす"
    assert w.get("user_id_from") == "token_uid", "会員はトークンの uid から取る。本文の値を信じると、ほかの人として申し込める（R4）"
    idem = w.get("idempotency") or {}
    assert "200" in str(idem.get("same_category_again")), "同じ種目のやり直しは、すでにある申し込みを 200 で返す（連打しても困らない）"


def test_4_1つのドキュメントに集めない():
    c = d().get("counter") or {}
    assert c.get("design") in ("sharded_capacity", "slots"), \
        "Firestore は1つのドキュメントの更新の速さに限りがある。定員を分けて持とう（sharded_capacity）"
    assert int(c.get("shards_per_category") or 0) >= 10, "毎秒150件を受けるには、少なくとも10個以上に分けよう"
    assert c.get("remaining_read_by") == "sum_aggregation", "残り枠は、枠を1つずつ読まず、sum の集計で読もう（読み取りの回数が減る）"


def test_5_流量の上限と費用():
    d_ = d()
    t = d_.get("throttling") or {}
    assert isinstance(t.get("max_instances"), int), "max_instances で、増えすぎ（費用と Firestore への負荷）を止めよう"
    pd = d_.get("personal_data") or {}
    assert pd.get("logs_contain_personal_data") is False, "ログに個人情報を出さない"
    c = d_.get("cost") or {}
    assert c.get("within_budget") is True and int(c.get("monthly_jpy", 10**9)) <= 10000, "受付の月でも1万円以内（R7）"
