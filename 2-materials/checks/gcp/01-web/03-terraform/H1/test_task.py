"""CG01-WEB-003-H1 のチェック内容（防災情報サイトを Google Cloud の Terraform で書く）。"""

import re

from helpers import TARGET, Terraform, block, ref


def tf():
    return Terraform(TARGET / "infra")


def var_default(t, v):
    r = ref(v)
    if isinstance(r, str) and r.startswith("var."):
        cfg = t.variables().get(r[4:])
        cfg = cfg[0] if isinstance(cfg, list) else (cfg or {})
        return cfg.get("default")
    return v


def test_1_バケットを非公開で守る():
    t = tf()
    b = t.resource("google_storage_bucket")
    assert b.get("uniform_bucket_level_access") is True, "uniform_bucket_level_access = true にして、権限を IAM だけで管理しよう"
    assert b.get("public_access_prevention") == "enforced", "public_access_prevention = \"enforced\" にして、allUsers に公開できないようにしよう"
    assert block(b, "versioning").get("enabled") is True, "サイトのバケットはバージョニングを有効にしよう"
    web = block(b, "website")
    assert web.get("main_page_suffix") == "index.html" and web.get("not_found_page") == "404.html", "website で main_page_suffix と not_found_page（404.html）を設定しよう"
    for m in t.resources("google_storage_bucket_iam_member").values():
        assert m.get("member") not in ("allUsers", "allAuthenticatedUsers"), "バケットを公開しない（allUsers に権限を渡さない）"


def test_2_ロードバランサーのサービスアカウントにだけ読ませる():
    t = tf()
    members = list(t.resources("google_storage_bucket_iam_member").values())
    lb = [m for m in members if "@https-lb.iam.gserviceaccount.com" in str(m.get("member"))]
    assert lb, "google_storage_bucket_iam_member で、service-<プロジェクト番号>@https-lb.iam.gserviceaccount.com に読み取りを許そう"
    assert lb[0].get("role") == "roles/storage.objectViewer", "渡すのは roles/storage.objectViewer（読み取りだけ）"
    assert "google_project" in str(lb[0].get("member")), "プロジェクト番号は書かずに、data \"google_project\" の number から作ろう"
    assert "google_compute_backend_bucket" in str(lb[0].get("depends_on")), "このサービスアカウントは、バックエンドバケットができてから使える。depends_on を付けよう"


def test_3_Cloud__CDNとキャッシュ():
    t = tf()
    bb = t.resource("google_compute_backend_bucket")
    assert bb.get("enable_cdn") is True, "バックエンドバケットで enable_cdn = true"
    cdn = block(bb, "cdn_policy")
    assert cdn.get("cache_mode") == "FORCE_CACHE_ALL", "非公開のバケットは no-cache を返す。cache_mode = \"FORCE_CACHE_ALL\" にしよう"
    assert "max_ttl" not in cdn, "FORCE_CACHE_ALL では max_ttl は使われない（plan に毎回差分が出る）。default_ttl で決めよう"
    ttl = var_default(t, cdn.get("default_ttl"))
    assert isinstance(ttl, int) and ttl <= 300, "R4：default_ttl は 300 秒以下にしよう"


def test_4_HTTPSと転送とヘッダー():
    t = tf()
    rules = t.resources("google_compute_global_forwarding_rule").values()
    ports = {str(r.get("port_range")) for r in rules}
    assert {"443", "80"} <= ports, "443（HTTPS）と 80（HTTP→HTTPS の転送）の、2つの転送ルールを作ろう"
    for r in rules:
        assert r.get("load_balancing_scheme") == "EXTERNAL_MANAGED", "load_balancing_scheme = \"EXTERNAL_MANAGED\"（グローバル外部アプリケーションロードバランサー）"
    redirects = [block(u, "default_url_redirect") for u in t.resources("google_compute_url_map").values() if u.get("default_url_redirect")]
    assert redirects and redirects[0].get("https_redirect") is True, "HTTP 用の URL マップで、default_url_redirect の https_redirect = true にしよう"
    assert t.resources("google_compute_target_https_proxy"), "google_compute_target_https_proxy で、証明書を付けた HTTPS の入口を作ろう"
    headers = " ".join(t.resource("google_compute_backend_bucket").get("custom_response_headers") or [])
    for h in ("Strict-Transport-Security", "X-Content-Type-Options", "X-Frame-Options"):
        assert h in headers, f"custom_response_headers に {h} を入れよう"


def test_5_アクセスの記録を90日残す():
    t = tf()
    lb = t.resources("google_logging_project_bucket_config")
    assert lb, "google_logging_project_bucket_config で、記録を残すログバケットを作ろう（_Default は30日）"
    days = var_default(t, next(iter(lb.values())).get("retention_days"))
    assert days == 90, "R8：retention_days を 90 にしよう"
    sinks = t.resources("google_logging_project_sink")
    assert sinks, "google_logging_project_sink で、このサイトの記録をログバケットに送ろう"
    s = next(iter(sinks.values()))
    assert "http_load_balancer" in str(s.get("filter")), "シンクの filter で、resource.type=\"http_load_balancer\" に絞ろう"
    assert "google_logging_project_bucket_config" in str(s.get("destination")), "シンクの destination を、作ったログバケットにしよう"


def test_6_状態ファイルと印とID():
    t = tf()
    assert "gcs" in t.backend(), "backend \"gcs\" で、状態ファイルを Cloud Storage に置こう"
    p = t.providers("google")[0]
    assert (p.get("default_labels") or {}).get("project") == "uitho-cloud", "default_labels で project = \"uitho-cloud\" を付けよう"
    assert str(p.get("project")).startswith("${var."), "プロジェクトのIDは変数で渡そう"
    for f in (TARGET / "infra").glob("*.tf"):
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"service-\d{6,}@", text), f"{f.name} にプロジェクト番号を書かない"
        assert not re.search(r"uitho-cloud-[0-9a-f]{6}\b", text), f"{f.name} にプロジェクトのIDを書かない"
