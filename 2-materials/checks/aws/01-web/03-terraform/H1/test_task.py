"""CA01-WEB-003-H1 のチェック内容（防災情報サイトを Terraform で書く）。

クラウドにはつながず、.tf を読み取って、設計とベストプラクティスの設定があるかを確かめる。
"""

import re

from helpers import TARGET, Terraform, block, ref


def tf():
    return Terraform(TARGET / "infra")


def value(t, v):
    """${var.x} なら、変数の default を返す。"""
    r = ref(v)
    if isinstance(r, str) and r.startswith("var."):
        return block(t.variables(), r[4:]).get("default") if isinstance(t.variables().get(r[4:]), list) else (t.variables().get(r[4:]) or {}).get("default")
    return v


def by_bucket(t, kind):
    """aws_s3_bucket_xxx を、対象のバケット（リソース名）ごとにまとめる。"""
    out = {}
    for cfg in t.resources(kind).values():
        m = re.match(r"aws_s3_bucket\.(\w+)\.(id|bucket)$", str(ref(cfg.get("bucket"))))
        if m:
            out[m.group(1)] = cfg
    return out


def site_bucket(t):
    """CloudFront のオリジンになっているバケットのリソース名。"""
    origin = block(t.resource("aws_cloudfront_distribution"), "origin")
    m = re.match(r"aws_s3_bucket\.(\w+)\.bucket_regional_domain_name", str(ref(origin.get("domain_name"))))
    assert m, "origin の domain_name は、aws_s3_bucket.<名前>.bucket_regional_domain_name にしよう（S3 の REST のエンドポイント）"
    return m.group(1)


def test_1_サイトのバケットを非公開で守る():
    t = tf()
    name = site_bucket(t)
    pab = by_bucket(t, "aws_s3_bucket_public_access_block").get(name)
    assert pab, f"aws_s3_bucket_public_access_block で、{name} の公開をふさごう"
    for k in ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets"):
        assert pab.get(k) is True, f"public_access_block の {k} を true にしよう"
    own = by_bucket(t, "aws_s3_bucket_ownership_controls").get(name)
    assert own and block(own, "rule").get("object_ownership") == "BucketOwnerEnforced", "ownership_controls で BucketOwnerEnforced にして、ACL を使わないようにしよう"
    ver = by_bucket(t, "aws_s3_bucket_versioning").get(name)
    assert ver and block(ver, "versioning_configuration").get("status") == "Enabled", "サイトのバケットはバージョニングを有効にして、間違えて上書きしても戻せるようにしよう"
    assert by_bucket(t, "aws_s3_bucket_server_side_encryption_configuration").get(name), "サイトのバケットの暗号化（server_side_encryption_configuration）を明示しよう"


def test_2_OACとバケットポリシーでCloudFrontからだけ読ませる():
    t = tf()
    assert t.resources("aws_cloudfront_origin_access_control"), "aws_cloudfront_origin_access_control（OAC）を書こう"
    oac = t.resource("aws_cloudfront_origin_access_control")
    assert oac.get("origin_access_control_origin_type") == "s3" and oac.get("signing_behavior") == "always", "OAC は origin_type = s3、signing_behavior = always"
    origin = block(t.resource("aws_cloudfront_distribution"), "origin")
    assert "aws_cloudfront_origin_access_control" in str(origin.get("origin_access_control_id")), "origin に origin_access_control_id を付けよう"
    found = False
    for doc in t.data("aws_iam_policy_document").values():
        for st in doc.get("statement", []):
            ids = [i for p in st.get("principals", []) for i in p.get("identifiers", [])]
            if "cloudfront.amazonaws.com" in ids:
                assert st.get("actions") == ["s3:GetObject"], "CloudFront に許すのは s3:GetObject だけにしよう（最小権限）"
                conds = {c.get("variable"): c for c in st.get("condition", [])}
                c = conds.get("AWS:SourceArn")
                assert c and "aws_cloudfront_distribution" in str(c.get("values")), "condition で AWS:SourceArn を、このディストリビューションの ARN に限ろう"
                found = True
    assert found, "data \"aws_iam_policy_document\" で、cloudfront.amazonaws.com に読み取りを許すポリシーを書こう"


def test_3_HTTPSとキャッシュをパスごとに分ける():
    t = tf()
    d = t.resource("aws_cloudfront_distribution")
    assert d.get("default_root_object") == "index.html", "default_root_object = \"index.html\""
    default = block(d, "default_cache_behavior")
    behaviors = [default] + list(d.get("ordered_cache_behavior") or [])
    for b in behaviors:
        assert b.get("viewer_protocol_policy") in ("redirect-to-https", "https-only"), "すべてのビヘイビアで、viewer_protocol_policy を redirect-to-https にしよう"
        assert b.get("cache_policy_id"), "ビヘイビアには cache_policy_id を付けよう（古い forwarded_values は使わない）"
        assert "forwarded_values" not in b, "forwarded_values は古い書き方。キャッシュポリシーを使おう"
    m = re.match(r"aws_cloudfront_cache_policy\.(\w+)\.id", str(ref(default.get("cache_policy_id"))))
    assert m, "既定のビヘイビアには、自分で作った HTML 用の aws_cloudfront_cache_policy を付けよう"
    policy = t.resources("aws_cloudfront_cache_policy")[m.group(1)]
    max_ttl = value(t, policy.get("max_ttl"))
    assert isinstance(max_ttl, int) and max_ttl <= 300, "R4：HTML 用のキャッシュポリシーの max_ttl は 300 秒以下にしよう"
    css = [b for b in behaviors[1:] if b.get("path_pattern") == "/css/*"]
    assert css, "ordered_cache_behavior で、/css/* を長くキャッシュしよう"
    assert "data.aws_cloudfront_cache_policy" in str(css[0].get("cache_policy_id")), "/css/* には、AWS の Managed-CachingOptimized（data で引く）を使おう"


def test_4_セキュリティヘッダーとエラーページ():
    t = tf()
    assert t.resources("aws_cloudfront_response_headers_policy"), "aws_cloudfront_response_headers_policy で、セキュリティヘッダーを付けよう"
    sec = block(t.resource("aws_cloudfront_response_headers_policy"), "security_headers_config")
    for k in ("strict_transport_security", "content_type_options", "frame_options"):
        assert sec.get(k), f"security_headers_config に {k} を入れよう"
    hsts = block(sec, "strict_transport_security")
    assert int(hsts.get("access_control_max_age_sec") or 0) >= 31536000, "HSTS の max-age は1年（31536000秒）以上にしよう"
    default = block(t.resource("aws_cloudfront_distribution"), "default_cache_behavior")
    assert "response_headers_policy" in str(default.get("response_headers_policy_id")), "既定のビヘイビアに response_headers_policy_id を付けよう"
    errs = t.resource("aws_cloudfront_distribution").get("custom_error_response") or []
    e403 = [e for e in errs if e.get("error_code") == 403]
    assert e403 and e403[0].get("response_code") == 404 and e403[0].get("response_page_path") == "/404.html", "custom_error_response で、403 を 404 の案内ページ（/404.html）にしよう"


def test_5_アクセスの記録を90日残す():
    t = tf()
    lc = t.resources("aws_s3_bucket_lifecycle_configuration")
    assert lc, "ログのバケットに、aws_s3_bucket_lifecycle_configuration で期限を付けよう"
    days = [value(t, block(r, "expiration").get("days")) for cfg in lc.values() for r in cfg.get("rule", [])]
    assert 90 in days, "R8：アクセスの記録は90日で消す（expiration の days = 90）"
    src = t.resources("aws_cloudwatch_log_delivery_source")
    assert src, "CloudFront の標準ログ（v2）は、aws_cloudwatch_log_delivery_source で設定しよう"
    s = next(iter(src.values()))
    assert s.get("log_type") == "ACCESS_LOGS", "log_type = \"ACCESS_LOGS\""
    alias = ref(s.get("provider"))
    assert alias and alias.startswith("aws."), "ログの配信の設定は us-east-1 で行う決まり。provider = aws.<別名> を付けよう"
    regions = {p.get("alias"): p.get("region") for p in t.providers("aws")}
    assert regions.get(alias[4:]) == "us-east-1", f"provider \"aws\" の alias \"{alias[4:]}\" の region を us-east-1 にしよう"
    assert t.resources("aws_cloudwatch_log_delivery") and t.resources("aws_cloudwatch_log_delivery_destination"), "delivery_destination（届け先）と delivery（つなぐもの）も書こう"


def test_6_状態ファイルと印とID():
    t = tf()
    b = t.backend().get("s3") or {}
    assert b.get("use_lockfile") is True and b.get("encrypt") is True, "backend \"s3\" に use_lockfile = true と encrypt = true を書こう"
    for p in t.providers("aws"):
        tags = (block(p, "default_tags").get("tags")) or {}
        tags = value(t, tags) if isinstance(tags, str) else tags
        assert tags, "どの provider \"aws\" にも default_tags を付けよう（us-east-1 の別名も）"
    for f in (TARGET / "infra").glob("*.tf"):
        assert not re.search(r"(?<!\d)\d{12}(?!\d)", f.read_text(encoding="utf-8")), f"{f.name} に12けたのアカウントIDを書かない。data \"aws_caller_identity\" で取り出そう"
    outs = t.outputs()
    for k in ("domain", "distribution_id", "site_bucket"):
        assert k in outs, f"output \"{k}\" を書こう（確かめ・無効化・アップロードで使う）"
