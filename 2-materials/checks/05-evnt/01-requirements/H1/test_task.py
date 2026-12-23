"""C01-EVNT-001-H1 のチェック内容（写真の処理の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_通知とキューと関数():
    p = d().get("platform") or {}
    aws, gcp = p.get("aws") or {}, p.get("gcp") or {}
    assert aws.get("trigger") == "s3_event_notification" and aws.get("queue") == "sqs_standard", \
        "S3 の通知を、SQS の標準キューに送ろう（S3 の通知は FIFO のキューに送れない）"
    assert aws.get("compute") == "lambda", "AWS の処理は Lambda"
    assert gcp.get("trigger") == "eventarc" and gcp.get("compute") == "cloud_run", "Google Cloud は Eventarc から Cloud Run"
    rej = p.get("rejected") or []
    assert len(rej) >= 2 and all(r.get("reason") for r in rej), "採らなかった案（定期実行の延長、S3 から直接）を、理由と一緒に書こう"


def test_2_バケットを分ける():
    b = d().get("buckets") or {}
    assert b.get("same_bucket") is False and b.get("upload") != b.get("public"), \
        "原本と出力のバケットを分けよう。同じバケットに書くと、書いた画像でまた通知が来て止まらなくなる"
    assert b.get("reason"), "分ける理由を書こう"
    assert isinstance(b.get("upload_lifecycle_days"), int), "原本を何日で消すか（ライフサイクル）を決めよう（R7・R8）"


def test_3_やり直しとDLQ():
    d_ = d()
    q, lam = d_.get("queue") or {}, d_.get("lambda") or {}
    assert q.get("dlq") is True, "何度やっても終わらないメッセージの行き先（DLQ）を作ろう"
    assert q.get("max_receive_count", 0) >= 5, "maxReceiveCount は、AWS の推奨どおり5以上に"
    assert q.get("visibility_timeout_s", 0) >= 6 * lam.get("timeout_s", 10**9), \
        "キューの可視性タイムアウトは、Lambda のタイムアウトの6倍以上（処理中に、ほかの実行へ渡らないように）"
    assert lam.get("partial_batch_response") is True, "ReportBatchItemFailures で、失敗した写真だけをやり直そう"
    assert "dlq" in str(q.get("alarm", "")), "DLQ にメッセージが入ったら気づけるように、アラームを（R4）"


def test_4_失敗を分ける():
    e = d().get("errors") or {}
    assert (e.get("permanent") or {}).get("action") == "record_and_ack", \
        "壊れた画像は、何度やり直しても壊れたまま。記録して、メッセージは終わりにしよう"
    assert (e.get("transient") or {}).get("action") == "retry", "一時的な失敗は、やり直そう"


def test_5_二回届いても一つ():
    d_ = d()
    i = d_.get("idempotency") or {}
    assert i.get("photo_id_from") == "object_key", "写真のIDは、原本のキー（アプリが上げるときに付ける）から取ろう"
    assert "{photo_id}" in str(i.get("output_keys")), "出力のキーは写真のIDから決めて、何度作っても同じ場所に"
    assert i.get("state_write") == "conditional_put", "「投稿済み」にするのは、まだないときだけ（条件付きの書き込み）"
    assert (d_.get("privacy") or {}).get("strip_metadata") is True, "公開する画像から Exif を捨てよう（R3）"
    o = d_.get("ordering") or {}
    assert o.get("rely_on_event_order") is False and o.get("sort_by") == "taken_at", \
        "通知の順番には頼らない。撮った日時（taken_at）で並べよう（R6）"
    assert (d_.get("gcp") or {}).get("max_delivery_attempts", 0) >= 5, "Pub/Sub のデッドレターの配信回数は、5以上（最小値）"
