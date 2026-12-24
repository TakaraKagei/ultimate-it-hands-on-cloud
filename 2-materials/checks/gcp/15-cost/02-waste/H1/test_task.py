"""CG01-COST-002-H1 のチェック内容（費用を2割減らす計画と、Cloud Storage のライフサイクル）。"""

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
    for r in ("ml-train-2", "ml-train-1", "old-snap-1", "old-disk-1", "unused-ip-1"):
        assert r in res, f"{r} の扱いを決めよう"
    gpu = next(a for a in p["actions"] if a["resource"] == "ml-train-1")
    assert gpu["kind"] == "schedule", "使っている GPU は、消さずに夜と週末に止める"
    assert abs(gpu["monthly_usd"] - 510 * 1.006) < 0.1, "730時間から220時間に減らした分（510時間）"


def test_3_こわさない():
    p = plan()
    for a in p["actions"]:
        assert a.get("owner") and a.get("risk") and a.get("how"), f"{a['id']}：owner・risk・how を書こう"
        if a["env"] == "prod":
            assert a["kind"] == "lifecycle", f"{a['id']}：本番は遅くしない（サーバーは変えない）"
        if a["kind"] in ("orphan_snapshot", "unattached_disk", "unattached_volume", "idle_address") and a["owner"] == "unknown":
            assert a.get("notify_days", 0) >= 7, f"{a['id']}：持ち主が分からないものは、1週間知らせてから"
        if a["kind"] in ("unattached_disk", "unattached_volume"):
            assert a.get("backup_first"), "ディスクは、消す前にスナップショットを取る"
    assert any("確約利用割引" in n["what"] for n in p["not_now"]), "約束の割引は、今回は案だけ"


def test_4_ライフサイクル():
    rules = lifecycle()["rule"]
    dele = [r for r in rules if r["action"]["type"] == "Delete"]
    assert dele and dele[0]["condition"]["age"] == 400, "400日で消す"
    sets = {r["action"]["storageClass"]: r["condition"]["age"] for r in rules if r["action"]["type"] == "SetStorageClass"}
    assert sets.get("NEARLINE", 0) >= 30, "最初の30日はよく見るので、Nearline へは30日から"
    cold = [a for c, a in sets.items() if c in ("COLDLINE", "ARCHIVE")]
    assert cold and min(cold) > sets["NEARLINE"], "そのあと、もっと冷たいクラスへ移す（逆向きには移せない）"
    for r in rules:
        if r["action"]["type"] == "SetStorageClass":
            assert r["condition"].get("matchesStorageClass"), "いまのクラスを matchesStorageClass で決め、順に移す"
    assert any(r["action"]["type"] == "AbortIncompleteMultipartUpload" for r in rules), "途中で止まったアップロードも片付ける"
