"""CG01-EVNT-002-H2 のチェック内容（Eventarc・Pub/Sub・Cloud Run をつなぐ手順）。"""

import re

from helpers import read


def s():
    return read("deploy.sh")


def test_1_バケットと公開の禁止():
    t = s()
    assert "set -euo pipefail" in t, "set -euo pipefail で、途中の失敗に気づこう"
    assert "--public-access-prevention" in t and "--uniform-bucket-level-access" in t, "バケットは公開を禁止し、権限はバケット単位に"
    assert "lifecycle" in t and '"age": 7' in t, "原本は7日で消す（ライフサイクル）"


def test_2_サービスアカウントを分ける():
    t = s()
    assert re.search(r"objectViewer", t) and re.search(r"objectUser", t), \
        "処理用は、原本は読むだけ（objectViewer）、出力は書く・上書き（objectUser）"
    assert "roles/run.invoker" in t and "eventarc.eventReceiver" in t, "トリガー用は、呼び出す（run.invoker）とイベントの受け取りだけ"
    assert "--no-allow-unauthenticated" in t, "処理のサービスは、だれでも呼べないように"
    assert not re.search(r"roles/(owner|editor|storage\.admin)", t), "強すぎる役割を付けない"


def test_3_イベントとエージェント():
    t = s()
    assert "google.cloud.storage.object.v1.finalized" in t, "オブジェクトができたとき（finalized）のイベント"
    assert re.search(r"storage service-agent\s*\|\s*tr -d", t), \
        "gcloud storage service-agent の出力は先頭に空白が付く。tr で取り除こう"
    assert "roles/pubsub.publisher" in t, "Cloud Storage のエージェントに pubsub.publisher を"
    assert re.search(r"^[^#\n]*--concurrency[ =]1\b", t, re.M), "計算に時間がかかる処理は、1インスタンス1件ずつ（--concurrency 1）"
    assert re.search(r"--max-instances[ =]\d+", t), "--max-instances で、増えすぎを止めよう"


def test_4_デッドレターと片付け():
    t = s()
    assert "--dead-letter-topic" in t and re.search(r"--max-delivery-attempts[ =]([5-9]|\d{2,})", t), \
        "トリガーのサブスクリプションに、デッドレターのトピックと、配信回数（5以上）を"
    assert "gcp-sa-pubsub" in t, "Pub/Sub のサービスエージェントに、デッドレターへの publisher と、元の subscriber を"
    assert "--min-retry-delay" in t, "やり直しの間隔（--min-retry-delay・--max-retry-delay）を決めよう"
    c = read("cleanup.sh")
    for what in ("eventarc triggers delete", "run services delete", "pubsub topics delete", "storage rm", "cloud-run-source-deploy"):
        assert what in c, f"cleanup.sh で {what} も消そう"
