"""C01-SVLS-001-H1 のチェック内容（エントリー受付の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_使った分だけのサービスを選ぶ():
    p = d().get("platform") or {}
    aws, gcp = p.get("aws") or {}, p.get("gcp") or {}
    assert aws.get("compute") == "lambda" and aws.get("data") in ("dynamodb_on_demand",), \
        "AWS は Lambda と、オンデマンドの DynamoDB（R5・R7：ふだんはほぼ0円）"
    assert gcp.get("data") == "firestore", "Google Cloud のデータは Firestore"
    assert p.get("rejected") and all(r.get("reason") for r in p["rejected"]), "採らなかった案を、理由と一緒に書こう"


def test_2_キーは使い方から決める():
    d_ = d()
    ids = [a.get("id") for a in d_.get("access_patterns") or []]
    assert len(ids) >= 4, "使い方（申し込む・自分の申し込みを見る・取り消す・残り枠を見る）を、先に並べよう"
    items = (d_.get("table") or {}).get("items") or {}
    entry, counter = items.get("entry") or {}, items.get("counter") or {}
    assert "user_id" in str(entry.get("pk")), "申し込みのキーに会員（user_id）を入れて、1人1件を、キーそのもので守ろう（R2）"
    assert "race" in str(entry.get("sk")).lower() or "race" in str(entry.get("pk")).lower(), "どの大会の申し込みかも、キーに入れよう"
    assert "capacity" in (counter.get("attributes") or []) and "entered" in (counter.get("attributes") or []), \
        "種目ごとの項目に、定員（capacity）と申し込み数（entered）を持たせよう"
    assert (d_.get("table") or {}).get("ttl_attribute"), "大会後90日で消すために、TTL の属性を決めよう（R6）"


def test_3_定員と二重を条件付きの取引で守る():
    w = d().get("entry_write") or {}
    assert w.get("method") == "transact_write_items", \
        "申し込みと数え上げを、1つの取引（transact_write_items）で。去年は「数えてから書く」の間に、ほかの人が割り込んだ"
    c = w.get("conditions") or {}
    assert "attribute_not_exists" in str(c.get("entry")), "申し込みは attribute_not_exists（まだないときだけ書く）"
    assert "<" in str(c.get("counter")) and "capacity" in str(c.get("counter")), "数え上げは entered < capacity のときだけ"
    assert w.get("user_id_from") == "token_sub", "会員はトークンの sub から取る。本文の値を信じると、ほかの人として申し込める（R4）"
    idem = w.get("idempotency") or {}
    assert "200" in str(idem.get("same_category_again")), "同じ種目のやり直しは、すでにある申し込みを 200 で返す（連打しても困らない）"


def test_4_Firestoreは1つのドキュメントに集めない():
    f = d().get("firestore") or {}
    assert f.get("counter_design") in ("sharded_capacity", "slots"), \
        "Firestore は1つのドキュメントの更新の速さに限りがある。定員を分けて持とう（sharded_capacity）"
    assert int(f.get("shards_per_category") or 0) >= 10, "毎秒150件を受けるには、少なくとも10個以上に分けよう"


def test_5_ログインと費用():
    d_ = d()
    a = d_.get("auth") or {}
    assert (a.get("aws") or {}).get("user_pool_tier") == "LITE", \
        "Cognito は何も指定しないと Essentials。この案件では Lite で足り、費用が半分以下になる"
    t = d_.get("throttling") or {}
    assert t.get("api_rate_per_sec") and t.get("lambda_reserved_concurrency"), "API の流量の上限と、Lambda の同時実行の上限を決めよう"
    pd = d_.get("personal_data") or {}
    assert pd.get("logs_contain_personal_data") is False, "ログに個人情報を出さない"
    c = d_.get("cost") or {}
    assert c.get("within_budget") is True and int(c.get("aws_monthly_jpy", 10**9)) <= 10000, "受付の月でも1万円以内（R7）"
