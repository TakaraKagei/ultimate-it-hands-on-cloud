"""翌週の枠を入れる（市の職員が、毎週金曜に動かす）。

使い方：python seed_slots.py --table uitho-aoba --start 2028-04-03 [--days 5] [--capacity 40]
すでにある枠は、上書きしない（予約の数を0に戻さない）。
"""

import argparse
import datetime

import boto3

AREAS = ("north", "south", "east", "west", "center")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    ap.add_argument("--start", required=True, help="最初の日（YYYY-MM-DD）")
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--capacity", type=int, default=40)
    a = ap.parse_args()
    ddb = boto3.client("dynamodb", region_name="ap-northeast-1")
    start = datetime.date.fromisoformat(a.start)
    made = 0
    for d in range(a.days):
        date = (start + datetime.timedelta(days=d)).isoformat()
        for area in AREAS:
            try:
                ddb.put_item(TableName=a.table, ConditionExpression="attribute_not_exists(pk)",
                             Item={"pk": {"S": f"SLOT#{date}"}, "sk": {"S": f"AREA#{area}"},
                                   "capacity": {"N": str(a.capacity)}, "reserved": {"N": "0"}})
                made += 1
            except ddb.exceptions.ConditionalCheckFailedException:
                pass
    print(f"枠を {made} 個入れました（{a.days}日 × {len(AREAS)}地区のうち）")


if __name__ == "__main__":
    main()
