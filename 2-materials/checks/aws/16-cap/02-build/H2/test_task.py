"""CA01-CAP-002-H2 のチェック内容（API・関数・表・監視を Terraform で書く）。"""

from helpers import TARGET, Terraform, block


def tf():
    return Terraform(TARGET / "infra")


def test_1_表():
    t = tf()
    tbl = t.resource("aws_dynamodb_table")
    assert tbl.get("billing_mode") == "PAY_PER_REQUEST", "オンデマンド（ふだんはほぼ0円、月曜の山にも合わせる）"
    assert block(tbl, "point_in_time_recovery").get("enabled") is True, "PITR で前の日の状態まで戻せるように（RPO 1日）"
    prov = t.providers("aws")
    tags = str([block(p, "default_tags") for p in prov])
    assert "project" in tags and "system" in tags, "default_tags で project・system を付ける"


def test_2_関数とAPI():
    t = tf()
    fn = t.resource("aws_lambda_function")
    assert fn.get("architectures") == ["arm64"], "arm64（同じ性能で安い）"
    assert "reserved_concurrent_executions" not in fn, "アカウントの上限が小さいと、予約の同時実行は付けられない"
    text = str(t.blocks)
    for r in ("GET /slots", "POST /reservations", "GET /reservations/{id}", "DELETE /reservations/{id}"):
        assert r in text, f"ルート {r} を作ろう"
    stage = t.resource("aws_apigatewayv2_stage")
    rs = block(stage, "default_route_settings")
    assert rs.get("throttling_rate_limit") and rs.get("throttling_burst_limit"), "API 全体を絞る（いたずらで費用が増えないように）"
    assert block(stage, "access_log_settings"), "アクセスの記録を残す"


def test_3_記録は1年():
    t = tf()
    groups = t.resources("aws_cloudwatch_log_group")
    assert len(groups) >= 2, "関数と API のロググループ"
    var = t.variables().get("log_retention_days")
    var = var[0] if isinstance(var, list) else (var or {})
    for g in groups.values():
        r = g.get("retention_in_days")
        assert r == 365 or ("log_retention_days" in str(r) and var.get("default") == 365), "保存は365日（RFP：1年）"


def test_4_監視():
    t = tf()
    alarms = t.resources("aws_cloudwatch_metric_alarm")
    names = " ".join(str(a.get("metric_name")) for a in alarms.values())
    for m in ("5xx", "Latency", "Errors", "Throttles"):
        assert m in names, f"{m} のアラームを作ろう"
    lat = next(a for a in alarms.values() if a.get("metric_name") == "Latency")
    assert lat.get("extended_statistic") == "p95" and lat.get("threshold") == 1000, "p95 が1秒（1000ms）を超えたら"
    assert all(a.get("alarm_actions") for a in alarms.values()), "アラームは SNS のトピックに知らせる"
