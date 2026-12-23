"""CG01-SVLS-002-H2 のチェック内容（枠を作るスクリプトと、デプロイの手順）。"""

import importlib.util
import re
import sys
import types

from helpers import TARGET, read


def load_seed():
    # google.cloud.firestore がなくても、plan だけを確かめられるようにする
    fake = types.ModuleType("google.cloud.firestore")
    fake.Client = object
    fake.FieldFilter = object
    sys.modules.setdefault("google", types.ModuleType("google"))
    sys.modules.setdefault("google.cloud", types.ModuleType("google.cloud"))
    sys.modules["google.cloud.firestore"] = fake
    sys.modules["google.cloud"].firestore = fake
    spec = importlib.util.spec_from_file_location("seed_under_test", TARGET / "seed.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_1_定員を枠に分ける():
    plan = load_seed().plan
    for capacity, shards in ((2000, 20), (1000, 20), (305, 20), (7, 3)):
        sizes = plan(capacity, shards)
        assert len(sizes) == shards, f"plan({capacity}, {shards}) は {shards} 個の枠を返そう"
        assert sum(sizes) == capacity, f"枠の合計は、必ず定員（{capacity}）にしよう。超えても足りなくてもだめ"
        assert max(sizes) - min(sizes) <= 1, "枠の大きさは、できるだけそろえよう（差は1まで）"
    src = read("seed.py")
    assert "batch" in src or "create(" in src, "枠は、すでにあるものを上書きしない（create、またはあるかを確かめてから）"


def test_2_専用のサービスアカウント():
    s = read("deploy.sh")
    assert "set -euo pipefail" in s, "set -euo pipefail で、途中の失敗に気づこう"
    assert re.search(r"--service-account", s), "関数は、専用のサービスアカウントで動かそう"
    assert "roles/datastore.user" in s, "権限は roles/datastore.user（Firestore の読み書き）だけ"
    assert not re.search(r"roles/(owner|editor|datastore\.owner)", s), "強すぎる役割を付けない"


def test_3_索引とTTL():
    s = read("deploy.sh")
    assert "indexes composite create" in s and "shards" in s, \
        "枠を「種目が同じ・残りがある」で探すには、複合インデックスが要る（ないと FAILED_PRECONDITION）"
    assert re.search(r"field-path=category", s) and re.search(r"field-path=remaining", s), "インデックスは category と remaining の2つの項目で"
    assert "ttls update" in s and "--enable-ttl" in s, "申し込みを大会の90日後に消す TTL のポリシーを設定しよう（R6）"


def test_4_関数の出し方():
    s = read("deploy.sh")
    assert "--function" in s and "--base-image" in s, "gcloud run deploy --source ... --function ... --base-image で、関数として出そう"
    assert re.search(r"--max-instances[ =]\d+", s), "--max-instances で、増えすぎ（費用と Firestore への負荷）を止めよう"
    assert "--allow-unauthenticated" in s, "ブラウザから呼ぶので、呼び出しは公開。ログインの確かめはアプリの中で"
    assert "project=uitho-cloud" in s, "ラベル project=uitho-cloud を付けよう"
