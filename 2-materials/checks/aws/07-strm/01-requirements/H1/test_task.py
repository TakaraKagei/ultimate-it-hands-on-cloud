"""CA01-STRM-001-H1 のチェック内容（温室センサーの設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_受け口と順番():
    i = d().get("ingest") or {}
    assert i.get("service") == "kinesis_data_streams", "受け口は Kinesis Data Streams"
    assert i.get("capacity_mode") == "provisioned" and i.get("shards") == 1, \
        "毎秒4件・約1KB なら、プロビジョンドの1シャードで足りる（1シャードは毎秒1,000件・1MB まで）"
    assert i.get("partition_key") == "device_id", "パーティションキーは device_id（同じセンサーの順番が保たれる）"
    assert (d().get("storage") or {}).get("service") == "firehose_to_s3", "残すのは Firehose で S3 へ"


def test_2_時刻と保存():
    s = d().get("storage") or {}
    assert s.get("partition_by") == "event_time", "測った時刻（event_time）で分ける。届いた日で分けると、遅れた値が別の日に入る"
    assert s.get("keep_days") == 730, "2年（730日）残す（R4）"
    t = d().get("time") or {}
    assert t.get("event_time") == "measured_at", "測った時刻は measured_at"
    assert t.get("alert_window") == "processing_time", "知らせる窓は、届いた時刻で数える（いまの状態を知らせたい）"
    late = t.get("late_after_s")
    assert isinstance(late, int) and 60 <= late <= 300, "遅れて届いた値で知らせない境目（late_after_s）を、1〜5分で決める"


def test_3_重複():
    u = d().get("dedup") or {}
    key = u.get("key") or []
    assert {"device_id", "seq"} <= set(key), "重複は、センサーと番号（device_id, seq）で見分ける"
    assert "measured_at" in key, "seq はセンサーの再起動で1に戻る。送り直しでも変わらない measured_at もキーに入れる"
    assert "シーケンス番号" in str(u.get("not_sequence_number", "")), "Kinesis のシーケンス番号で見分けない理由を書こう（送り直すと変わる）"
    assert u.get("detector_scope") == "hot_only", "検知役が重複を確かめるのは、数える値（暑い値）だけ（全部だと月に900万回を超える）"


def test_4_知らせ方():
    a = d().get("alerts") or {}
    hot = a.get("hot") or {}
    assert hot.get("threshold_c") == 35, "35℃以上"
    assert (hot.get("datapoints") or 0) >= 2 and (hot.get("of_periods") or 0) > (hot.get("datapoints") or 0), \
        "一度だけでは鳴らさない（R2）：『3分のうち2回』のように、datapoints < of_periods にする"
    assert (hot.get("notify_within_min") or 99) <= 5, "5分以内に知らせる（R1）"
    assert (a.get("farm_silent") or {}).get("page") is True, "全部止まったら、すぐ知らせる"
    assert (a.get("device_silent") or {}).get("page") is False, "1台だけ止まったときは、夜中に起こさない（R2）"
    b = d().get("bad_messages") or {}
    assert "firehose_error_prefix" in (b.get("handling") or []), "Firehose で変換できない値は、エラー用の場所（error_output_prefix）へ"
    assert b.get("never") == "block_the_stream", "直らない値で、流れ全体を止めない"
