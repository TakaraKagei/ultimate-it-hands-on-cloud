"""翌週の枠を入れる（市の職員が、毎週金曜に動かす）。

使い方：python seed_slots.py --project <プロジェクトID> --database uitho-aoba --start 2028-04-03 [--days 5] [--capacity 40]
すでにある枠は、上書きしない（予約の数を0に戻さない）。

認証：アプリケーションのデフォルト認証情報（gcloud auth application-default login）を使う。
環境変数 GOOGLE_OAUTH_ACCESS_TOKEN があれば、そのトークンを使う（Terraform と同じ）。
"""

import argparse
import datetime
import os

from google.api_core import exceptions as gexc
from google.cloud import firestore

AREAS = ("north", "south", "east", "west", "center")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--database", required=True)
    ap.add_argument("--project")
    ap.add_argument("--start", required=True, help="最初の日（YYYY-MM-DD）")
    ap.add_argument("--days", type=int, default=5)
    ap.add_argument("--capacity", type=int, default=40)
    a = ap.parse_args()
    creds = None
    if os.environ.get("GOOGLE_OAUTH_ACCESS_TOKEN"):
        from google.oauth2.credentials import Credentials
        creds = Credentials(os.environ["GOOGLE_OAUTH_ACCESS_TOKEN"])
    db = firestore.Client(project=a.project, database=a.database, credentials=creds)
    start = datetime.date.fromisoformat(a.start)
    made = 0
    for d in range(a.days):
        date = (start + datetime.timedelta(days=d)).isoformat()
        for area in AREAS:
            try:
                db.collection("slots").document(f"{date}_{area}").create(
                    {"date": date, "area": area, "capacity": a.capacity, "reserved": 0})
                made += 1
            except gexc.AlreadyExists:
                pass
    print(f"枠を {made} 個入れました（{a.days}日 × {len(AREAS)}地区のうち）")


if __name__ == "__main__":
    main()
