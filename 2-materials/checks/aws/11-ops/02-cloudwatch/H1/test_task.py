"""CA01-OPS-002-H1 のチェック内容（CloudWatch で SLO を見張る）。"""

import re

from helpers import read


def test_1_ログとトレース():
    a = read("infra/api.tf")
    assert re.search(r"retention_in_days\s*=\s*\d+", a), "ロググループは先に作り、保存期間を決めよう"
    assert re.search(r'mode\s*=\s*"Active"', a), "Lambda の X-Ray のトレースを有効に（Active）"
    assert "detailed_metrics_enabled = true" in re.sub(r"\s+=\s+", " = ", a), "ルートごとのメトリクスを出そう"
    assert "access_log_settings" in a, "API の入口のアクセスログを残そう"


def test_2_燃え方のアラーム():
    m = read("infra/monitoring.tf")
    assert "aws_cloudwatch_composite_alarm" in m and " AND " in m, "短い窓と長い窓の両方が鳴ったときだけ起こす（複合アラーム）"
    assert re.search(r"short\s*=\s*300", m) and re.search(r"long\s*=\s*3600", m), "窓は 5分と 1時間"
    assert "fast_burn_rate * (1 - var.slo_availability)" in m, "しきい値は 燃え方 × (1 - SLO)"
    assert '"5xx"' in m and '"Count"' in m, "失敗の数（5xx）÷ 件数"


def test_3_ルートの次元():
    m = read("infra/monitoring.tf")
    assert 'Resource = "/checkout"' in re.sub(r"\s+=\s+", " = ", m), \
        "HTTP API のルートごとのメトリクスは、Method と Resource の次元で選ぶ"
    assert "Route =" not in m, "Route という次元はない（list-metrics で確かめよう）"
    assert re.search(r'extended_statistic\s*=\s*"p95"', m), "待ち時間は p95 で見よう"


def test_4_ダッシュボード():
    m = read("infra/monitoring.tf")
    assert "aws_cloudwatch_dashboard" in m, "最初に見る画面"
    assert "stats count(*)" in m and "release" in m and "coupon" in m, "失敗の内訳（版・クーポン）を Logs Insights で"
    assert "aws_sns_topic" in m and "alarm_actions" in m, "起こすアラームの通知先"
