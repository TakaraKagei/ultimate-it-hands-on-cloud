"""障害のときに、CloudWatch Logs Insights で失敗の内訳と、影響の大きさを調べる（CA01-OPS-003）。

使い方：python investigate.py [さかのぼる分（既定 60）]
  1. 失敗を、版・クーポン・エラーの種類ごとに数え、いちばん多い組を出す
  2. 注文の件数と失敗を1分ごとに数え、失敗が多かった時間と、失敗の合計を出す
"""

import sys
import time

LOG_GROUP = "/aws/lambda/uitho-kodama-api"
CAUSES = 'filter level = "ERROR" | stats count(*) as n by release, coupon, error | sort n desc'
TIMELINE = 'filter path = "/checkout" | stats count(*) as total, sum(status >= 500) as bad by bin(1m) as minute'


def parse(results):
    """get_query_results の results（[[{"field":…, "value":…}]]）を、辞書のリストにする。@ptr は捨てる。"""
    return [{f["field"]: f["value"] for f in row if f["field"] != "@ptr"} for row in results]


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


def incident_window(timeline, threshold=0.05):
    """1分ごとの {minute, total, bad} から、失敗の割合が threshold を超えた最初と最後の分、その間の件数と失敗の数。"""
    rows = sorted(timeline, key=lambda r: r["minute"])
    hot = [r for r in rows if int(r["total"]) and int(r["bad"]) / int(r["total"]) > threshold]
    if not hot:
        return None
    first, last = hot[0]["minute"], hot[-1]["minute"]
    inside = [r for r in rows if first <= r["minute"] <= last]
    return {"first": first, "last": last, "minutes": len(inside),
            "total": sum(int(r["total"]) for r in inside), "bad": sum(int(r["bad"]) for r in inside)}


def run(query, minutes):
    import boto3

    logs = boto3.client("logs", region_name="ap-northeast-1")
    now = int(time.time())
    qid = logs.start_query(logGroupName=LOG_GROUP, startTime=now - minutes * 60, endTime=now,
                           queryString=query)["queryId"]
    while True:
        r = logs.get_query_results(queryId=qid)
        if r["status"] in ("Complete", "Failed", "Cancelled", "Timeout"):
            return parse(r["results"])
        time.sleep(1)


def main(argv=None):
    argv = argv or sys.argv[1:]
    minutes = int(argv[0]) if argv else 60
    causes = run(CAUSES, minutes)
    for r in causes[:10]:
        print(f"{r['n']:>6}  {r.get('release')}  {r.get('coupon')}  {r.get('error')}")
    print("いちばん多い：", top_cause(causes))
    print("影響：", incident_window(run(TIMELINE, minutes)))


if __name__ == "__main__":
    main()
