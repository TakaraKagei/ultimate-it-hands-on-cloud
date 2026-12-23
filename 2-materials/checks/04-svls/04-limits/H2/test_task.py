"""C01-SVLS-004-H2 のチェック内容（上限の見積もり）。"""

import math

from helpers import load_yaml

Y = "limits.yml"


def test_1_Lambdaの同時実行数():
    d = load_yaml(Y)
    lam, rps = d["aws"]["lambda"], d["peak"]["rps"]
    need = math.ceil(rps * lam["duration_s"])
    assert lam["needed_concurrency"] == need, f"同時実行数 ＝ 毎秒の件数 × 1件の秒数 ＝ {rps} × {lam['duration_s']} ＝ {need}"
    assert lam["account_quota"] == 10, "このアカウントで測った同時実行の上限（002 で 503 が出た理由）を書こう"
    if lam["account_quota"] < need:
        assert lam["action"] == "request_increase", "上限が必要数より小さい。受付の前に引き上げを申請しよう（request_increase）"


def test_2_API_Gatewayの絞り():
    a = load_yaml(Y)["aws"]["api_gateway"]
    rps = load_yaml(Y)["peak"]["rps"]
    assert a["stage_rate"] >= rps, "ステージの絞りが、ピークより小さいと、正しい利用者まで止めてしまう"
    assert a["stage_rate"] <= a["account_rate"], "ステージの絞りは、アカウント全体の上限より小さく"


def test_3_DynamoDBの数え上げ():
    d = load_yaml(Y)
    ddb = d["aws"]["dynamodb"]
    assert ddb["wcu_per_entry_on_counter"] == 2, "トランザクションの書き込みは、1項目につき2回分（WCU）"
    wcu = d["peak"]["entry_rps"] * ddb["wcu_per_entry_on_counter"]
    assert ddb["counter_wcu_per_s"] == wcu, f"数え上げの項目に集まる WCU ＝ {d['peak']['entry_rps']} × 2 ＝ {wcu}"
    assert ddb["shard_counter"] == (wcu > ddb["partition_limit_wcu"]), "パーティションの上限を超えるときだけ、数え上げを分けよう"


def test_4_Cloud_Runとクライアント():
    d = load_yaml(Y)
    cr = d["gcp"]["cloud_run"]
    need = math.ceil(d["peak"]["rps"] * cr["duration_s"] / cr["concurrency"])
    assert cr["needed_instances"] == need, f"インスタンス数 ＝ 毎秒の件数 × 秒数 ÷ 1つが同時に受ける数 ＝ {need}"
    assert cr["max_instances"] >= need, "max_instances が必要数より小さいと、ピークでリクエストが待たされる"
    assert d["gcp"]["firestore"]["shards"] > 1, "Firestore の数え上げは、枠に分けよう（003 の測定）"
    c = d["client"]
    assert 409 not in c["retry_on"] and 503 in c["retry_on"], "送り直すのは 503 など。409 は送り直さない"
    assert c["max_attempts"] <= 6 and c["budget_s"] <= 30, "送り直しの回数と待ち時間には上限を"
