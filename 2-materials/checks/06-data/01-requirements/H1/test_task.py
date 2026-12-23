"""C01-DATA-001-H1 のチェック内容（データ分析基盤の設計）。"""

from helpers import load_yaml


def d():
    return load_yaml("design.yml")


def test_1_層を分ける():
    layers = d().get("layers") or {}
    assert {"raw", "curated", "summary"} <= set(layers), "layers に raw・curated・summary の3つ"
    assert layers["raw"].get("format") == "csv", "raw は届いたままの CSV で残す（R6：あとで集計をやり直せる）"
    assert layers["curated"].get("format") == "parquet", "分析用は、列ごとに読める形（parquet）に"
    assert layers["curated"].get("partition_key") == "sale_date", "分析用の表は、営業日（sale_date）で分ける"


def test_2_パーティションと時刻():
    p = d().get("partition") or {}
    assert p.get("key") == "sale_date", "パーティションの列は sale_date"
    why = str(p.get("why_not_sold_at", ""))
    assert "UTC" in why, "sold_at（TIMESTAMP）で分けない理由：パーティションの境目は UTC になる"
    assert p.get("aws_granularity") == "month", "AWS は月ごと（1回の CTAS で作れるパーティションは100まで。1日分は小さすぎる）"
    assert p.get("require_filter") is True, "日付の条件がないクエリを断る（require_filter: true）"


def test_3_権限と費用の守り():
    a = d().get("access") or {}
    assert a.get("member_id_raw") == ["trusted_analysts"], "会員番号そのものは、2人（trusted_analysts）だけ"
    assert a.get("analysts") == "pseudonymized_view", "ほかの分析担当には、会員キーにしたビュー"
    assert a.get("store_managers") == "own_store_only", "店長は自分の店だけ"
    g = d().get("cost_guards") or {}
    assert {"require_partition_filter", "maximum_bytes_billed"} <= set(g.get("gcp") or []), \
        "Google Cloud：日付の条件を必須にし、1回のクエリの上限（maximum_bytes_billed）を付ける"
    assert "workgroup_bytes_scanned_cutoff" in (g.get("aws") or []), "AWS：ワークグループで、1回に読める量の上限"


def test_4_品質と毎朝の集計():
    q = d().get("quality") or {}
    assert q.get("when") == "before_load", "確かめるのは、集計に入れる前"
    need = {"missing_store", "control_totals", "duplicate_sale_id"}
    assert need <= set(q.get("checks") or []), f"checks に少なくとも {sorted(need)}（先月の、届いていない2店を思い出そう）"
    assert q.get("on_failure") == "do_not_load_and_alert", "問題があれば、集計せずに知らせる（少ない数字のまま出さない）"
    dl = d().get("daily") or {}
    assert dl.get("timezone") == "Asia/Tokyo" and str(dl.get("schedule", "99")) < "09:00", "9時（日本時間）より前に動かす"
    assert dl.get("idempotency") == "delete_then_insert_by_date", "その日の分を消してから入れる（何回動いても1回分）"
    assert dl.get("retry_on_quality_error") is False, "品質の問題は、やり直しても直らない"
