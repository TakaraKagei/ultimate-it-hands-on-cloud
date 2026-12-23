"""CG01-STRM-003-H2 のチェック内容（push の呼び方・ログベースの指標・アラート）。"""

import json
import re

from helpers import load_yaml, read


def sh():
    return re.sub(r"(?m)^\s*#[^\n]*", "", read("deploy.sh"))


def test_1_呼び方():
    s = sh()
    assert "--no-allow-unauthenticated" in s, "Cloud Run は、認証なしでは呼べないようにする"
    assert "--push-auth-service-account" in s, "push は、サービスアカウントの ID トークンを付けて呼ぶ"
    assert re.search(r"run\s+services\s+add-iam-policy-binding[\s\S]*?roles/run\.invoker", s), \
        "push で呼ぶサービスアカウントに、このサービスだけの run.invoker"
    assert "--dead-letter-topic" in s and "--min-retry-delay" in s, "失敗は間隔を空けて送り直し、だめならデッドレターへ"


def test_2_ログベースの指標():
    m = load_yaml("monitoring/hot_metric.yaml")
    f = str(m.get("filter", ""))
    assert 'jsonPayload.msg="hot"' in f.replace(" ", ""), "検知役が msg=hot と書いたログを数える"
    assert "house" in (m.get("labelExtractors") or {}), "棟（house）をラベルにして、どの棟か分かるように"


def test_3_アラート():
    hot = json.loads(read("monitoring/hot_policy.json"))
    c = hot["conditions"][0].get("conditionThreshold") or {}
    assert "uitho-hinata-hot" in c.get("filter", ""), "ログベースの指標（user/uitho-hinata-hot）を見る"
    d = int(str(c.get("duration", "0s")).rstrip("s"))
    assert d >= 60, "duration（再テストの時間）を付ける。0 だと、1回超えただけで鳴る"
    agg = (c.get("aggregations") or [{}])[0]
    assert "metric.label.house" in agg.get("groupByFields", []), "棟ごとにまとめる（groupByFields に metric.label.house）"
    silent = json.loads(read("monitoring/silent_policy.json"))
    assert "conditionAbsent" in silent["conditions"][0], "全部止まったら：指標がない（conditionAbsent）"


def test_4_片付け():
    c = read("cleanup.sh")
    for name in ("uitho-hinata-detector", "monitoring policies delete", "logging metrics delete"):
        assert name in c, f"片付けで消すもの：{name}"
