"""CA01-SVLS-002-H2 のチェック内容（API Gateway・Lambda・DynamoDB・Cognito を Terraform で書く）。"""

from helpers import TARGET, Terraform, block


def tf():
    return Terraform(TARGET / "infra")


def test_1_テーブルと定員の項目():
    t = tf()
    tbl = t.resource("aws_dynamodb_table")
    assert tbl.get("billing_mode") == "PAY_PER_REQUEST", "billing_mode = \"PAY_PER_REQUEST\"（ふだんは0、集中しても前もって決めなくてよい）"
    ttl = block(tbl, "ttl")
    assert ttl.get("enabled") is True and ttl.get("attribute_name") == "expires_at", "TTL で、大会の90日後に消そう（R6）"
    assert block(tbl, "point_in_time_recovery").get("enabled") is True, "point_in_time_recovery を有効に（誤って消したときに戻せる）"
    item = t.resource("aws_dynamodb_table_item")
    lc = block(item, "lifecycle")
    assert "item" in str(lc.get("ignore_changes")), \
        "定員の項目は ignore_changes = [item]。そうしないと、次の apply で entered が 0 に戻る"


def test_2_ログインはLiteで():
    t = tf()
    pool = t.resource("aws_cognito_user_pool")
    assert pool.get("user_pool_tier") == "LITE", "user_pool_tier = \"LITE\"（何も書かないと ESSENTIALS で、費用が倍以上）"
    assert pool.get("username_attributes") == ["email"], "メールアドレスでログイン（username_attributes = [\"email\"]）"
    c = t.resource("aws_cognito_user_pool_client")
    assert c.get("generate_secret") is False, "ブラウザのアプリは秘密を守れない。generate_secret = false"
    v = t.variables().get("allow_admin_auth")
    v = v[0] if isinstance(v, list) else (v or {})
    flows = str(c.get("explicit_auth_flows"))
    if "ADMIN_USER_PASSWORD" in flows:
        assert v and v.get("default") is False, "管理者のログインの流れは、動作確認のときだけ（変数で、既定は false）"


def test_3_トークンを確かめてから呼ぶ():
    t = tf()
    a = t.resource("aws_apigatewayv2_authorizer")
    assert a.get("authorizer_type") == "JWT", "authorizer_type = \"JWT\""
    jwt = block(a, "jwt_configuration")
    assert "aws_cognito_user_pool" in str(jwt.get("issuer")), "issuer は Cognito のユーザープール"
    assert "aws_cognito_user_pool_client" in str(jwt.get("audience")), "audience は、このアプリのクライアントだけ"
    routes = t.resources("aws_apigatewayv2_route")
    keys = {}
    for r in routes.values():
        each = r.get("for_each")
        rk = str(r.get("route_key"))
        if each and "each" in rk:
            for k in ("POST /entries", "GET /entries/me", "DELETE /entries/me"):
                keys[k] = r
        else:
            keys[rk] = r
    for k in ("POST /entries", "GET /entries/me", "DELETE /entries/me"):
        assert k in keys or any(k in str(r) for r in routes.values()) or "private_routes" in str(routes), f"{k} のルートを書こう"
        r = keys.get(k)
        if r:
            assert r.get("authorization_type") == "JWT", f"{k} は authorization_type = \"JWT\"（ログインした人だけ）"
    slots = keys.get("GET /slots")
    assert slots is not None and slots.get("authorization_type") in (None, "NONE"), "GET /slots は、ログインなしで見られるように"
    stage = t.resource("aws_apigatewayv2_stage")
    rs = block(stage, "default_route_settings")
    assert rs.get("throttling_rate_limit") and rs.get("throttling_burst_limit"), "ステージで、流量の上限（throttling）を決めよう"
    assert block(stage, "access_log_settings"), "アクセスログを残そう（429 や 503 の理由が分かる）"


def test_4_Lambdaの形と権限():
    t = tf()
    fn = t.resource("aws_lambda_function")
    assert fn.get("architectures") == ["arm64"], "architectures = [\"arm64\"]（同じ性能なら安い）"
    assert str(fn.get("runtime", "")).startswith("python3.1"), "runtime は python3.13 など、新しいもの"
    env = block(block(fn, "environment"), "variables") if isinstance(block(fn, "environment").get("variables"), list) else block(fn, "environment").get("variables") or {}
    assert "TABLE" in env, "テーブルの名前は環境変数 TABLE で渡そう"
    doc = t.data("aws_iam_policy_document").get("fn")
    assert doc, "data \"aws_iam_policy_document\" \"fn\" に、Lambda の権限を書こう"
    acts = [a for s in doc.get("statement", []) for a in s.get("actions", [])]
    for a in acts:
        assert "*" not in a, f"{a}：* を使わず、要る操作だけ"
    for bad in ("dynamodb:Scan", "dynamodb:DeleteTable", "dynamodb:Query"):
        assert bad not in acts, f"{bad} は、この API には要らない"
    ddb = [s for s in doc.get("statement", []) if any(a.startswith("dynamodb:") for a in s.get("actions", []))]
    assert ddb and all("aws_dynamodb_table" in str(s.get("resources")) for s in ddb), "DynamoDB の権限は、このテーブルだけ"
    assert t.resource("aws_lambda_permission").get("principal") == "apigateway.amazonaws.com", "API Gateway から呼べるように、aws_lambda_permission を書こう"
