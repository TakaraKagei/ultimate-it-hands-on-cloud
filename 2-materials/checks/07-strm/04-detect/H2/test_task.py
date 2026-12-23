"""C01-STRM-004-H2 のチェック内容（Google Cloud の検知役とアラート）。"""

import json
import re

from helpers import load_yaml, read


def sh():
    return re.sub(r"(?m)^\s*#[^\n]*", "", read("deploy_gcp.sh"))


def test_1_検知役():
    code = read("detector/gcp_main.py")
    assert re.search(r"\.create\s*\(", code) and "AlreadyExists" in code, \
        "Firestore の create（同じ名前があれば失敗）で、2回目の配達を数えない"
    blk = re.search(r"except\s+BadReading[^\n]*\n((?:[ \t]{8,}[^\n]*\n)+)", code)
    assert blk and re.search(r"return\s*\(\s*\"\"\s*,\s*204\s*\)", blk.group(1)), \
        "壊れた値は記録して 204 を返す（500 を返すと、Pub/Sub が送り直し続ける）"
    m = re.search(r"if\s+j\[\"hot\"\]\s*:([\s\S]*?)log\(\s*\"ERROR\"", code) or re.search(r"elif\s+j\[\"hot\"\]\s*:([\s\S]*?)log\(\s*\"ERROR\"", code)
    assert m and "first_time" in m.group(1), "重複を確かめるのは、暑い値だけ（全部だと Firestore の無料枠を超える）"


def test_2_呼び方():
    s = sh()
    assert "--no-allow-unauthenticated" in s, "Cloud Run は、認証なしでは呼べないようにする"
    assert "--push-auth-service-account" in s, "push は、サービスアカウントの ID トークンを付けて呼ぶ"
    assert re.search(r"run\s+services\s+add-iam-policy-binding[\s\S]*?roles/run\.invoker", s), \
        "push で呼ぶサービスアカウントに、このサービスだけの run.invoker"
    assert "--dead-letter-topic" in s and "--min-retry-delay" in s, "失敗は間隔を空けて送り直し、だめならデッドレターへ"


def test_3_ログベースの指標():
    m = load_yaml("monitoring/hot_metric.yaml")
    f = str(m.get("filter", ""))
    assert 'jsonPayload.msg="hot"' in f.replace(" ", ""), "検知役が msg=hot と書いたログを数える"
    assert "house" in (m.get("labelExtractors") or {}), "棟（house）をラベルにして、どの棟か分かるように"


def test_4_アラート():
    hot = json.loads(read("monitoring/hot_policy.json"))
    c = hot["conditions"][0].get("conditionThreshold") or {}
    assert "uitho-hinata-hot" in c.get("filter", ""), "ログベースの指標（user/uitho-hinata-hot）を見る"
    d = int(str(c.get("duration", "0s")).rstrip("s"))
    assert d >= 60, "duration（再テストの時間）を付ける。0 だと、1回超えただけで鳴る"
    agg = (c.get("aggregations") or [{}])[0]
    assert "metric.label.house" in agg.get("groupByFields", []), "棟ごとにまとめる（groupByFields に metric.label.house）"
    silent = json.loads(read("monitoring/silent_policy.json"))
    assert "conditionAbsent" in silent["conditions"][0], "全部止まったら：指標がない（conditionAbsent）"
