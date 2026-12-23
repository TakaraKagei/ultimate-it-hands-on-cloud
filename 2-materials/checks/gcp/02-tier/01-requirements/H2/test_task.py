"""CG01-TIER-001-H2 のチェック内容（3層の設計を design.yml にまとめる）。"""

import math

import yaml

from helpers import TARGET, load_yaml


def design():
    return load_yaml("design.yml")


def peak_and_usable():
    import csv

    with open(TARGET / "requests.csv", encoding="utf-8") as f:
        peak = max(int(r["rpm"]) for r in csv.DictReader(f))
    lt = yaml.safe_load((TARGET / "load_test.yml").read_text(encoding="utf-8"))
    return peak, lt["capacity_rpm"] * lt["target_utilization"]


def test_1_ゾーンが止まっても山を受ける():
    d = design()
    av, cp = d.get("availability") or {}, d.get("compute") or {}
    zones = av.get("zones")
    assert isinstance(zones, int) and zones >= 2, "R3：availability.zones は2以上"
    assert av.get("survive_zone_loss") is True, "R3：survive_zone_loss: true（1つのゾーンが止まっても続ける）"
    peak, usable = peak_and_usable()
    need = math.ceil(peak / ((zones - 1) * usable))
    got = cp.get("per_zone_at_peak")
    assert isinstance(got, int) and got >= need, f"山のとき、1つのゾーンに {need} 台以上要る（残りのゾーンだけで {peak:,} を受けるため）"
    assert isinstance(cp.get("min_instances"), int) and cp["min_instances"] >= zones, "夜も、1つのゾーンに1台は残そう（min_instances ≥ zones）"
    assert cp.get("access") == "os_login_iap", "R7：SSH の鍵を配らず、OS Login と IAP で入ろう"
    assert cp.get("external_ip") is False, "VM に外部 IP を付けない"


def test_2_ネットワーク():
    n = design().get("network") or {}
    assert n.get("vpc") == "custom", "サブネットを自分で決める、カスタムモードの VPC にしよう"
    assert n.get("db_connectivity") == "private_service_access", "Cloud SQL は、プライベートサービスアクセスで、プライベート IP だけでつなごう"
    assert n.get("egress") in ("cloud_nat", "pga_only"), "egress は cloud_nat か pga_only。VM ごとの外部 IP は避けよう"
    assert len(str(n.get("egress_reason") or "")) >= 20, "egress_reason に、選んだ理由を書こう"
    assert n.get("private_google_access") is True, "Secret Manager などへ行くために、限定公開の Google アクセスを有効にしよう"


def test_3_データベースを守る():
    db = design().get("database") or {}
    assert db.get("availability_type") == "REGIONAL", "R3：availability_type: REGIONAL（高可用性構成）"
    assert not str(db.get("tier", "")).startswith(("db-f1", "db-g1")), "共有コアは SLA の対象外。本番は専用コアにしよう"
    assert db.get("public_ip") is False, "R5：public_ip: false"
    assert isinstance(db.get("backup_retention_days"), int) and db["backup_retention_days"] >= 1, "バックアップを1日以上残そう"
    assert db.get("point_in_time_recovery") is True, "R4：直前5分まで戻すには、ポイントインタイムリカバリ"
    assert design().get("secrets", {}).get("db_password") == "secret_manager", "パスワードは Secret Manager に置こう"


def test_4_予算と採らなかった案():
    d = design()
    cost = d.get("cost") or {}
    assert isinstance(cost.get("monthly_jpy"), int) and cost["monthly_jpy"] <= 50000, "R8：月5万円以内の見積もりを書こう"
    rejected = d.get("rejected") or []
    assert len(rejected) >= 3, "採らなかった案を3つ以上、理由とともに書こう"
    for r in rejected:
        assert r.get("option") and len(str(r.get("reason") or "")) >= 10, "rejected のそれぞれに option と reason を書こう"
