"""C01-STRM-002-H1 のチェック内容（Pub/Sub → BigQuery サブスクリプション）。"""

import json
import re

from helpers import TARGET, read


def sql(name):
    return re.sub(r"--[^\n]*", "", read(f"sql/{name}"))


def sh(name):
    return re.sub(r"(?m)^\s*#[^\n]*", "", read(name))


def test_1_スキーマ():
    s = json.loads(read("sensor.avsc"))
    assert s.get("type") == "record", "Avro のスキーマは type: record"
    f = {x["name"]: x["type"] for x in s.get("fields", [])}
    need = {"device_id": "string", "house_id": "string", "seq": "long", "measured_at": "string", "temp_c": "double"}
    for k, v in need.items():
        assert f.get(k) == v, f"{k} の型は {v}（sensor_sample.json を見よう）"


def test_2_表():
    t = sql("01_readings.sql")
    assert re.search(r"PARTITION\s+BY\s+DATE\s*\(\s*measured_at\s*\)", t, re.I), "測った日（DATE(measured_at)）で分ける"
    assert re.search(r"require_partition_filter\s*=\s*TRUE", t, re.I), "日付の条件がないクエリを断る"
    assert re.search(r"partition_expiration_days\s*=\s*730", t, re.I), "2年（730日）を過ぎた日は自動で消す"
    for col in ("message_id", "publish_time", "subscription_name", "attributes"):
        assert re.search(rf"\b{col}\b", t), f"write_metadata で Pub/Sub が足す列（{col}）も、表に作っておく"
    assert re.search(r"\bmeasured_at\s+TIMESTAMP\b", t, re.I), "measured_at は TIMESTAMP（+09:00 付きの文字を、時刻として書ける）"


def test_3_重複を除くビュー():
    v = sql("02_readings_clean.sql")
    m = re.search(r"PARTITION\s+BY\s+([^)]*?)\s+ORDER\s+BY", v, re.I)
    assert m, "ROW_NUMBER() OVER (PARTITION BY … ORDER BY …) で、同じ値に番号を振ろう"
    keys = {k.strip().split(".")[-1] for k in m.group(1).split(",")}
    assert {"device_id", "seq"} <= keys, "重複は device_id と seq で見分ける（message_id は、送り直すと変わる）"
    assert "message_id" not in keys, "message_id で見分けない。送り直された値は、別の message_id で届く"
    assert "measured_at" in keys, \
        "PARTITION BY に measured_at も入れる。seq は再起動で1に戻る。使う側の日付の条件も、表まで届く（入れないと require_partition_filter で断られる）"
    assert re.search(r"\brn\s*=\s*1\b", v), "番号が1の行だけ残す"


def test_4_つなぎ方():
    s = sh("setup_gcp.sh")
    assert re.search(r"--message-encoding[ =]JSON", s), "トピックにスキーマを付け、JSON で受ける（--schema・--message-encoding JSON）"
    assert "--use-table-schema" in s and "--write-metadata" in s, "表の列に合わせて書き（--use-table-schema）、Pub/Sub の情報も書く（--write-metadata）"
    assert "--dead-letter-topic" in s, "書けない値はデッドレターへ（--dead-letter-topic）"
    g = re.search(r"GRANT\s+\\?`?roles/bigquery\.dataEditor\\?`?\s+ON\s+TABLE\s+\S*readings\b", s, re.I)
    assert g, "Pub/Sub のサービスエージェントには、表（ON TABLE … readings）だけに書く権限を付ける"
    assert not re.search(r"projects\s+add-iam-policy-binding[^\n]*bigquery\.dataEditor", s), \
        "プロジェクト全体の dataEditor は広すぎる"
    assert re.search(r"topics\s+add-iam-policy-binding[^\n]*\n?[^\n]*roles/pubsub\.publisher", s), \
        "Pub/Sub のサービスエージェントが、デッドレターのトピックへ送れるようにする（pubsub.publisher）"
    assert (TARGET / "cleanup_gcp.sh").exists(), "片付けの cleanup_gcp.sh も作ろう"
