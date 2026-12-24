"""CG01-OPS-002-H2 のチェック内容（通信を流し、アラームが鳴るまでを測る）。"""

from helpers import load, load_yaml


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def test_1_まとめ方():
    t = load("traffic")
    rows = [("products", 200, 80)] * 30 + [("checkout", 200, 150)] * 18 + [("checkout", 502, 140), ("checkout", 0, 15000)]
    s = t.summarize(rows)
    assert s["products"]["n"] == 30 and s["products"]["errors"] == 0, "種類ごとの件数と失敗"
    assert s["checkout"]["errors"] == 2, "5xx と、届かなかったもの（0）を失敗に数えよう"
    assert s["products"]["p95"] == 80, "p95（成功したものだけで）"
    assert s["checkout"]["p95"] is None, "成功が20件より少ないときは、p95 を出さない"


def test_2_鳴るまで():
    r = load_yaml("results.yml").get("fast_burn") or {}
    for k in ("short_alarm_seconds", "long_alarm_seconds", "page_seconds"):
        assert num(r.get(k)), f"fast_burn.{k}：失敗を起こしてから鳴るまでの秒数"
    assert r["page_seconds"] >= max(r["short_alarm_seconds"], r["long_alarm_seconds"]), "起こすのは、両方が鳴ってから"
    assert num(r.get("ok_seconds")), "直してから、起こすアラームが止まるまで"


def test_3_遅さと内訳():
    r = load_yaml("results.yml")
    assert num((r.get("latency") or {}).get("alarm_seconds")), "遅くしてから、p95 のアラームが鳴るまで"
    assert (r.get("logs") or {}).get("filter"), "失敗の内訳を出した、ログの絞り込み（gcloud logging read の filter）"
    assert len(r.get("observations") or []) >= 2, "気づいたこと（2つ以上）"
