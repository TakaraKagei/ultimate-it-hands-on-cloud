"""CA01-WEB-001-H2 のチェック内容（防災情報サイトの設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_配信元を公開しない():
    o = d().get("origin") or {}
    assert o.get("service") == "s3", "配信の元（origin.service）は、静的なファイルを置く s3 にしよう"
    assert o.get("public") is False, "R9：配信の元は公開しない（origin.public: false）"
    assert o.get("access") == "oac", "CloudFront からだけ読めるようにする方式は oac（OAI は古い方式）"


def test_2_料金の形を見積もりから選ぶ():
    c = d().get("cdn") or {}
    assert c.get("service") == "cloudfront", "cdn.service は cloudfront"
    pricing = c.get("pricing")
    assert pricing in ("payg", "free", "pro", "business"), "cdn.pricing は payg・free・pro・business のどれか"
    assert pricing != "free", "台風の月は、無料プランの枠の約5倍になる（estimate.py の結果）。災害のときに配信が調整されるおそれがある"
    assert pricing != "business", "いちばん多い月でも Pro の枠の約半分。月200ドルは、R6（月3,000円）を大きく超える"
    reason = str(c.get("reason") or "")
    assert len(reason) >= 40, "cdn.reason に、選んだ理由を、見積もりの数字や要件の番号を使って書こう"
    if pricing == "payg":
        ops = d().get("operations") or {}
        assert ops.get("budget_alert") is True, "従量課金には上限がない。operations.budget_alert: true で、使いすぎに気づけるようにしよう"


def test_3_HTTPSとキャッシュ():
    x = d()
    assert (x.get("https") or {}).get("viewer_protocol_policy") in ("redirect-to-https", "https-only"), "R5：HTTP で来たら HTTPS に転送する（redirect-to-https）"
    cache = x.get("cache") or {}
    html = cache.get("html_ttl_seconds")
    assets = cache.get("assets_ttl_seconds")
    assert isinstance(html, int) and 0 <= html <= 300, "R4：HTML のキャッシュは5分（300秒）以内にしよう"
    assert isinstance(assets, int) and assets >= 86400, "変わらない CSS・画像は、1日（86400秒）以上キャッシュして、配信元への負荷と費用を減らそう"
    assert cache.get("urgent_update") in ("invalidation", "short_ttl"), "急ぎの更新を、どう届けるか（invalidation など）を決めよう"


def test_4_記録と運用():
    x = d()
    log = x.get("logging") or {}
    assert log.get("enabled") is True and log.get("retention_days") == 90, "R8：アクセスの記録を90日残そう"
    ops = x.get("operations") or {}
    assert ops.get("servers_to_manage") == 0, "R11：職員はサーバーを管理できない。管理するサーバーを0台にしよう"


def test_5_選ばなかった案と理由():
    rejected = d().get("rejected") or []
    options = {r.get("option") for r in rejected if isinstance(r, dict) and len(str(r.get("reason") or "")) >= 15}
    assert "ec2_web_server" in options, "サーバー（EC2）で配る案を、なぜ選ばなかったか書こう"
    assert "s3_website_public" in options, "S3 のウェブサイト機能で公開する案を、なぜ選ばなかったか書こう（HTTPS と公開の観点）"
