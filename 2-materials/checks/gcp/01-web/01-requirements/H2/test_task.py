"""CG01-WEB-001-H2 のチェック内容（防災情報サイトの設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_配信元を公開しない():
    o = d().get("origin") or {}
    assert o.get("service") == "gcs", "配信の元（origin.service）は、静的なファイルを置く gcs（Cloud Storage）にしよう"
    assert o.get("public") is False, "R9：配信の元は公開しない（origin.public: false）"
    assert o.get("access") == "lb_service_account", "ロードバランサーのサービスアカウントにだけ読ませよう（origin.access: lb_service_account）"


def test_2_CDNとキャッシュ():
    x = d()
    c = x.get("cdn") or {}
    assert c.get("service") == "cloud_cdn", "cdn.service は cloud_cdn"
    assert c.get("cache_mode") == "FORCE_CACHE_ALL", "非公開のバケットの応答には、キャッシュしない印が付く。cache_mode は FORCE_CACHE_ALL にしよう"
    assert len(str(c.get("reason") or "")) >= 40, "cdn.reason に、選んだ理由を、見積もりの数字や要件の番号を使って書こう"
    assert (x.get("https") or {}).get("http_to_https_redirect") is True, "R5：HTTP で来たら HTTPS に転送しよう"
    cache = x.get("cache") or {}
    html = cache.get("html_ttl_seconds")
    assert isinstance(html, int) and 0 <= html <= 300, "R4：HTML のキャッシュは5分（300秒）以内にしよう"
    assert cache.get("urgent_update") in ("invalidation", "short_ttl"), "急ぎの更新を、どう届けるか（invalidation など）を決めよう"


def test_3_記録と運用():
    x = d()
    log = x.get("logging") or {}
    assert log.get("enabled") is True and log.get("retention_days") == 90, "R8：アクセスの記録を90日残そう"
    assert log.get("destination") == "log_bucket", "ふつうの置き場所（_Default）は30日で消える。90日のログバケットに送ろう"
    ops = x.get("operations") or {}
    assert ops.get("servers_to_manage") == 0, "R11：職員はサーバーを管理できない。管理するサーバーを0台にしよう"
    assert ops.get("budget_alert") is True, "Cloud CDN には上限も無料枠もない。予算の知らせを付けよう"


def test_4_予算に収まらないことを正直に書く():
    cost = d().get("cost") or {}
    normal, peak = cost.get("normal_month_jpy"), cost.get("peak_month_jpy")
    assert isinstance(normal, (int, float)) and 3300 <= normal <= 4200, "estimate.py の結果から、ふつうの月の費用（円）を書こう"
    assert isinstance(peak, (int, float)) and 7500 <= peak <= 9500, "estimate.py の結果から、いちばん多い月の費用（円）を書こう"
    assert cost.get("fits_budget") is False, "R6（月3,000円）に収まるか？　数字で判断しよう"
    assert cost.get("action") == "ask_customer", "予算に収まらないとき、技術者が勝手に決めてよい？　お客さまに相談しよう（action: ask_customer）"
    assert len(str(cost.get("question") or "")) >= 30, "お客さまへの質問（cost.question）を、数字を入れて書こう"


def test_5_選ばなかった案と理由():
    rejected = d().get("rejected") or []
    options = {r.get("option") for r in rejected if isinstance(r, dict) and len(str(r.get("reason") or "")) >= 15}
    assert "compute_engine_web_server" in options, "サーバー（Compute Engine）で配る案を、なぜ選ばなかったか書こう"
    assert "public_bucket" in options, "バケットを公開して配る案を、なぜ選ばなかったか書こう"
