"""CA01-TIER-001-H2 のチェック内容（3層の設計を design.yml にまとめる）。"""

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
    azs = av.get("azs")
    assert isinstance(azs, int) and azs >= 2, "R3：availability.azs は2以上"
    assert av.get("survive_az_loss") is True, "R3：survive_az_loss: true（1つのゾーンが止まっても続ける）"
    peak, usable = peak_and_usable()
    need = math.ceil(peak / ((azs - 1) * usable))
    got = cp.get("per_az_at_peak")
    assert isinstance(got, int) and got >= need, f"山のとき、1つのゾーンに {need} 台以上要る（残りのゾーンだけで {peak:,} を受けるため）"
    assert cp.get("access") == "session_manager", "R7：SSH の鍵ではなく、Session Manager で入ろう"


def test_2_ネットワークを3つに分ける():
    n = design().get("network") or {}
    assert set(n.get("subnets") or []) >= {"public", "app", "db"}, "サブネットを public・app・db に分けよう"
    assert n.get("db_route_to_internet") is False, "R5：データベースのサブネットには、外への道を作らない"
    assert n.get("egress") in ("regional_nat", "zonal_nat_per_az", "endpoints"), \
        "egress は regional_nat・zonal_nat_per_az・endpoints のどれか。zonal_single は R3 に合わない"
    assert len(str(n.get("egress_reason") or "")) >= 20, "egress_reason に、選んだ理由を書こう"


def test_3_データベースを守る():
    db = design().get("database") or {}
    assert db.get("multi_az") is True, "R3：multi_az: true"
    assert db.get("publicly_accessible") is False, "R5：publicly_accessible: false"
    assert isinstance(db.get("backup_retention_days"), int) and db["backup_retention_days"] >= 1, "バックアップを1日以上残そう"
    assert db.get("point_in_time_recovery") is True, "R4：直前5分まで戻すには、ポイントインタイムリカバリ"
    assert design().get("secrets", {}).get("db_password") == "secrets_manager", "パスワードは Secrets Manager に置こう"


def test_4_予算と採らなかった案():
    d = design()
    cost = d.get("cost") or {}
    assert isinstance(cost.get("monthly_jpy"), int) and cost["monthly_jpy"] <= 50000, "R8：月5万円以内の見積もりを書こう"
    rejected = d.get("rejected") or []
    assert len(rejected) >= 3, "採らなかった案を3つ以上、理由とともに書こう"
    for r in rejected:
        assert r.get("option") and len(str(r.get("reason") or "")) >= 10, "rejected のそれぞれに option と reason を書こう"
