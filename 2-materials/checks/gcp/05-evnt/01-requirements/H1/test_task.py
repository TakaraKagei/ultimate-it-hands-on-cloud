"""CG01-EVNT-001-H1 のチェック内容（写真の処理の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_通知と関数():
    p = d().get("platform") or {}
    assert p.get("trigger") == "eventarc" and p.get("transport") == "pubsub", \
        "Cloud Storage の finalized のイベントを、Eventarc（Pub/Sub で運ぶ）で受けよう"
    assert p.get("compute") == "cloud_run" and p.get("state") == "firestore", "処理は Cloud Run、状態は Firestore"
    rej = p.get("rejected") or []
    assert len(rej) >= 2 and all(r.get("reason") for r in rej), "採らなかった案（定期実行の延長など）を、理由と一緒に書こう"


def test_2_バケットを分ける():
    b = d().get("buckets") or {}
    assert b.get("same_bucket") is False and b.get("upload") != b.get("public"), \
        "原本と出力のバケットを分けよう。同じバケットに書くと、書いた画像でまた通知が来て止まらなくなる"
    assert b.get("reason"), "分ける理由を書こう"
    assert isinstance(b.get("upload_lifecycle_days"), int), "原本を何日で消すか（ライフサイクル）を決めよう（R7・R8）"


def test_3_やり直しとデッドレター():
    dl = d().get("delivery") or {}
    assert dl.get("dead_letter_topic") is True, "何度やっても終わらないイベントの行き先（デッドレターのトピック）を作ろう"
    assert 5 <= int(dl.get("max_delivery_attempts", 0)) <= 100, "配信の回数は5〜100（Pub/Sub の決まり）"
    assert dl.get("dead_letter_hold_subscription") is True, \
        "デッドレターのトピックに、溜めておくサブスクリプションを付けよう。付けないと、移したイベントが残らない"
    r = dl.get("retry_delay_s") or {}
    assert r.get("min", 0) > 0, "やり直しの間隔をあけよう。すぐに戻すと、混んでいるときにさらに混む"
    assert "dead" in str(dl.get("alarm", "")), "デッドレターにイベントが入ったら気づけるように、アラームを（R4）"


def test_4_Cloud_Runの設定と失敗():
    d_ = d()
    c = d_.get("cloud_run") or {}
    assert c.get("concurrency") == 1, "画像の処理は1件で CPU を使い切る。1つのインスタンスで1件ずつ（concurrency 1）"
    assert c.get("allow_unauthenticated") is False, "Eventarc のサービスアカウントだけが呼べるようにしよう"
    e = d_.get("errors") or {}
    assert (e.get("permanent") or {}).get("action") == "record_and_ack", \
        "壊れた画像は、何度やり直しても壊れたまま。記録して、2xx で終えよう"
    assert (e.get("transient") or {}).get("action") == "retry", "一時的な失敗は、500 を返してやり直してもらおう"


def test_5_二回届いても一つ():
    d_ = d()
    i = d_.get("idempotency") or {}
    assert i.get("photo_id_from") == "object_name", "写真のIDは、原本のオブジェクト名（アプリが上げるときに付ける）から取ろう"
    assert "{photo_id}" in str(i.get("output_keys")), "出力の名前は写真のIDから決めて、何度作っても同じ場所に"
    assert i.get("state_write") == "create_if_absent", "「投稿済み」にするのは、まだないときだけ（Firestore の create）"
    assert (d_.get("privacy") or {}).get("strip_metadata") is True, "公開する画像から Exif を捨てよう（R3）"
    o = d_.get("ordering") or {}
    assert o.get("rely_on_event_order") is False and o.get("sort_by") == "taken_at", \
        "通知の順番には頼らない。撮った日時（taken_at）で並べよう（R6）"
