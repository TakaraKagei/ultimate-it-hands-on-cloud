"""障害のときに、Cloud Logging のログから失敗の内訳と、影響の大きさを調べる（CG01-OPS-003）。

使い方：python investigate.py [さかのぼる分（既定 60）]
  1. アプリのログの失敗を、版・クーポン・エラーの種類ごとに数え、いちばん多い組を出す
  2. Cloud Run のリクエストのログで、注文の件数と失敗を1分ごとに数え、失敗が多かった時間と、失敗の合計を出す
gcloud logging read の結果（JSON）を、手元で数える。
"""

import json
import subprocess
import sys
from collections import Counter

SERVICE = 'resource.type="cloud_run_revision" AND resource.labels.service_name="uitho-kodama-api"'
ERRORS = SERVICE + ' AND severity>=ERROR AND jsonPayload.error:*'
REQUESTS = (SERVICE + ' AND logName:"run.googleapis.com%2Frequests"'
            ' AND httpRequest.requestMethod="POST" AND httpRequest.requestUrl=~"/checkout$"')


def causes(entries):
    """アプリのログ（jsonPayload）を、(release, coupon, error) ごとに数え、多い順の辞書のリストにする。"""
    c = Counter()
    for e in entries:
        p = e.get("jsonPayload") or {}
        c[(p.get("release"), p.get("coupon"), p.get("error"))] += 1
    return [{"release": k[0], "coupon": k[1], "error": k[2], "n": n} for k, n in c.most_common()]


def top_cause(rows):
    """いちばん多い (release, coupon, error) と件数。行がなければ None。"""
    if not rows:
        return None
    r = max(rows, key=lambda x: int(x.get("n", 0)))
    return r.get("release"), r.get("coupon"), r.get("error"), int(r["n"])


def share(rows, key, value):
    """失敗のうち、key が value のものの割合。"""
    total = sum(int(r["n"]) for r in rows)
    part = sum(int(r["n"]) for r in rows if r.get(key) == value)
    return part / total if total else 0.0


def timeline(entries):
    """リクエストのログを、1分ごとの {minute, total, bad} にする（minute は "2027-07-01T12:34" の形、UTC）。"""
    t = {}
    for e in entries:
        m = e["timestamp"][:16]
        r = t.setdefault(m, {"minute": m, "total": 0, "bad": 0})
        r["total"] += 1
        if int((e.get("httpRequest") or {}).get("status", 0)) >= 500:
            r["bad"] += 1
    return sorted(t.values(), key=lambda r: r["minute"])


def incident_window(rows, threshold=0.05):
    """1分ごとの {minute, total, bad} から、失敗の割合が threshold を超えた最初と最後の分、その間の件数と失敗の数。"""
    rows = sorted(rows, key=lambda r: r["minute"])
    hot = [r for r in rows if int(r["total"]) and int(r["bad"]) / int(r["total"]) > threshold]
    if not hot:
        return None
    first, last = hot[0]["minute"], hot[-1]["minute"]
    inside = [r for r in rows if first <= r["minute"] <= last]
    return {"first": first, "last": last, "minutes": len(inside),
            "total": sum(int(r["total"]) for r in inside), "bad": sum(int(r["bad"]) for r in inside)}


def read(filter_, minutes, limit=50000):
    out = subprocess.run(["gcloud", "logging", "read", filter_, f"--freshness={minutes}m", f"--limit={limit}",
                          "--format=json"], capture_output=True, text=True, check=True).stdout
    return json.loads(out or "[]")


def main(argv=None):
    argv = argv or sys.argv[1:]
    minutes = int(argv[0]) if argv else 60
    rows = causes(read(ERRORS, minutes))
    for r in rows[:10]:
        print(f"{r['n']:>6}  {r['release']}  {r['coupon']}  {r['error']}")
    print("いちばん多い：", top_cause(rows))
    print("影響：", incident_window(timeline(read(REQUESTS, minutes))))


if __name__ == "__main__":
    main()
