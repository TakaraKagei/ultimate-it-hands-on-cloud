"""CA01-COST-002-H1 のチェック内容（費用を2割減らす計画と、S3 のライフサイクル）。"""

import json

from helpers import TARGET, load_yaml


def plan():
    return load_yaml("savings.yml")


def lifecycle():
    return json.loads((TARGET / "lifecycle.json").read_text(encoding="utf-8"))


def test_1_目標():
    p = plan()
    assert abs(p["target_usd"] - p["baseline_usd"] * p["target_percent"] / 100) < 0.01, "目標は baseline の2割"
    total = round(sum(a["monthly_usd"] for a in p["actions"]), 2)
    assert abs(total - p["total_monthly_usd"]) < 0.01, f"total_monthly_usd は actions の合計（{total}）"
    assert total >= p["target_usd"], "目標に届く計画にしよう"


def test_2_見つけたものと予定():
    p = plan()
    res = {r for a in p["actions"] for r in (a["resource"] if isinstance(a["resource"], list) else [a["resource"]])}
    for r in ("i-0d4ml00dev000002", "i-0c3ml00dev000001", "snap-0c9old000001", "vol-0a7old0000001", "eipalloc-0d0unused1"):
        assert r in res, f"{r} の扱いを決めよう"
    gpu = next(a for a in p["actions"] if a["resource"] == "i-0c3ml00dev000001")
    assert gpu["kind"] == "schedule", "使っている GPU は、消さずに夜と週末に止める"
    assert abs(gpu["monthly_usd"] - 510 * 1.006) < 0.1, "730時間から220時間に減らした分（510時間）"


def test_3_こわさない():
    p = plan()
    for a in p["actions"]:
        assert a.get("owner") and a.get("risk") and a.get("how"), f"{a['id']}：owner・risk・how を書こう"
        if a["env"] == "prod":
            assert a["kind"] in ("gp2_to_gp3", "lifecycle"), f"{a['id']}：本番は遅くしない（サーバーは変えない）"
        if a["kind"] in ("orphan_snapshot", "unattached_volume", "idle_address") and a["owner"] == "unknown":
            assert a.get("notify_days", 0) >= 7, f"{a['id']}：持ち主が分からないものは、1週間知らせてから"
        if a["kind"] == "unattached_volume":
            assert a.get("backup_first"), "ボリュームは、消す前にスナップショットを取る"
    assert any("Savings Plans" in n["what"] or "Reserved" in n["what"] for n in p["not_now"]), "約束の割引は、今回は案だけ"


def test_4_ライフサイクル():
    rules = lifecycle()["Rules"]
    r = next(x for x in rules if x.get("Expiration"))
    assert r["Status"] == "Enabled" and r["Expiration"]["Days"] == 400, "400日で消す"
    days = {t["StorageClass"]: t["Days"] for t in r.get("Transitions", [])}
    assert days.get("STANDARD_IA", 0) >= 30, "最初の30日はよく見るので、Standard-IA へは30日から"
    cold = [d for c, d in days.items() if c in ("GLACIER_IR", "GLACIER", "DEEP_ARCHIVE")]
    assert cold and min(cold) >= days["STANDARD_IA"] + 30, "Standard-IA から次のクラスへは、30日以上あける（S3 が断る）"
    assert any(x.get("AbortIncompleteMultipartUpload") for x in rules), "途中で止まったアップロードも片付ける"
