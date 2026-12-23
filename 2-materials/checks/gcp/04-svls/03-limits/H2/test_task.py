"""CG01-SVLS-003-H2 のチェック内容（上限の見積もり）。"""

import math

from helpers import load_yaml

Y = "limits.yml"


def test_1_Cloud_Runのインスタンス数():
    d = load_yaml(Y)
    cr = d["cloud_run"]
    need = math.ceil(d["peak"]["rps"] * cr["duration_s"] / cr["concurrency"])
    assert cr["needed_instances"] == need, f"インスタンス数 ＝ 毎秒の件数 × 秒数 ÷ 1つが同時に受ける数 ＝ {need}"
    assert cr["max_instances"] >= need, "max_instances が必要数より小さいと、ピークでリクエストが待たされる"


def test_2_Firestoreの枠():
    d = load_yaml(Y)
    assert d["firestore"]["shards"] > 1, "Firestore の数え上げは、枠に分けよう（02 の測定）"


def test_3_クライアントの送り直し():
    c = load_yaml(Y)["client"]
    assert 409 not in c["retry_on"] and 503 in c["retry_on"], "送り直すのは 503 など。409 は送り直さない"
    assert c["max_attempts"] <= 6 and c["budget_s"] <= 30, "送り直しの回数と待ち時間には上限を"
