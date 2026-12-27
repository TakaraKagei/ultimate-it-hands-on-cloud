"""CG01-WEB-001-D1 のチェック内容（防災情報サイトの構成図、Google Cloud 版）。

ここで確かめるのは、図の骨組み（だれが、何を通って、どこにつながるか）だけです。
選んだ理由や、足りない部品は、Claude のレビューで確かめます。
"""

from diagram import find, linked, load, reach

STAFF = ("職員", "担当", "管理者", "cms", "staff", "admin", "github")
USER = ("市民", "スマホ", "利用者", "ユーザー", "ブラウザ", "user", "users", "client")
FRONT = ("ロードバランサー", "ロードバランサ", "負荷分散", "load balancer", "load balancing", "lb", "cdn")
STORE = ("cloud storage", "gcs", "storage", "バケット", "bucket")
LOG = ("ログ", "記録", "log", "logs", "logging")


def parts():
    d = load()
    staff = find(d, *STAFF)
    front = find(d, *FRONT)
    return d, find(d, *USER) - staff, front, find(d, *STORE) - front, staff


def test_1_図形と矢印を読める():
    d = load()
    assert len(d.nodes) >= 4, "図形が少なすぎます。見る人・配る仕組み・ファイルの置き場所・更新する人を描こう"
    hint = "端が図形につながっていない矢印があります。矢印の端を、図形が青く光るところで離そう" if d.loose else "図形と図形を矢印でつなごう"
    assert len(d.edges) >= 3, f"図形どうしをつなぐ矢印が {len(d.edges)} 本です。{hint}"


def test_2_必要な部品がある():
    d, user, front, store, staff = parts()
    assert user, "見る人（市民のスマホ）を描こう。図形の名前に「市民」「スマホ」などを入れる"
    assert front, "HTTPS で受けて配る入口（外部アプリケーションロードバランサー）を描こう（R5）"
    assert find(d, "cdn"), "世界中の近くから配る仕組み（Cloud CDN）を、図のどこかに描こう（R2・R3）"
    assert store, "HTML と PDF の置き場所（Cloud Storage のバケット）を描こう（R7）"
    assert staff, "ページを更新する人（市の職員）を描こう（R4・R7）"


def test_3_市民は入口を通って見る():
    d, user, front, store, _ = parts()
    assert not linked(d, user, store), "R9：市民のスマホからバケットに直接つなぐ矢印があります。バケットは公開せず、ロードバランサーからだけ読めるようにしよう"
    assert reach(d, user, front, avoid=store), "市民のスマホから、ロードバランサー（Cloud CDN）への矢印を描こう"


def test_4_入口は置き場所から取ってくる():
    d, _, front, store, _ = parts()
    assert linked(d, front, store), "ロードバランサー（Cloud CDN）が、手元にないファイルをバケットに取りに行く矢印を描こう"


def test_5_更新の道すじと記録():
    d, _, _, store, staff = parts()
    assert reach(d, staff, store), "職員がバケットにファイルを置く矢印を描こう（R7）"
    logged = find(d, *LOG) or any(any(w in label.lower() for w in LOG) for _, _, label in d.edges)
    assert logged, "R8：だれがいつ見たかの記録（ログ）を、どこに残すかを図に描こう"


def test_6_サーバーを持たない():
    d = load()
    assert not find(d, "compute engine", "gce", "vm", "インスタンス"), "R11：職員はサーバーを管理できない。Compute Engine を使わずに配る形を考えよう"
