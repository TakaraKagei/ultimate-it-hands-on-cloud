"""定員を、種目ごとに SHARDS 個の枠に分けて作る（受付の前に1回だけ）。

  python seed.py half=2000 10k=1000
すでに枠があるときは作らない（申し込みのある枠を、上書きしないため）。
"""

import os
import sys

from google.cloud import firestore

RACE_ID = os.environ.get("RACE_ID", "2027")
SHARDS = int(os.environ.get("SHARDS", "20"))


def plan(capacity, shards=SHARDS):
    """定員を shards 個に、できるだけ同じ数ずつ分ける（合計は必ず定員）。"""
    base, extra = divmod(capacity, shards)
    return [base + (1 if i < extra else 0) for i in range(shards)]


def main(args):
    db = firestore.Client(project=os.environ.get("PROJECT_ID"))
    shards = db.collection("races").document(RACE_ID).collection("shards")
    for arg in args:
        category, capacity = arg.split("=")
        sizes = plan(int(capacity))
        existing = list(shards.where(filter=firestore.FieldFilter("category", "==", category)).limit(1).stream())
        if existing:
            print(f"{category}：枠はもうある。作らない")
            continue
        batch = db.batch()
        for i, size in enumerate(sizes):
            batch.create(shards.document(f"{category}-{i:02d}"), {"category": category, "capacity": size, "remaining": size})
        batch.commit()
        print(f"{category}：{len(sizes)} 個の枠に {sum(sizes)} 人分")


if __name__ == "__main__":
    main(sys.argv[1:])
