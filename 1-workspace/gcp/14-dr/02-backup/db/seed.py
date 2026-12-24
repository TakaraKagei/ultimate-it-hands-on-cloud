"""Cloud SQL の仕訳のデータベースに、練習のデータを入れる（最初からあるファイル）。

使い方：
  gcloud sql instances describe <インスタンス> --format="value(serverCaCert.cert)" > server-ca.pem
  export DB_PASSWORD=$(terraform output -raw db_password)   # 画面に出さない
  python seed.py --host <db_ip>
"""

import argparse
import json
import os

import journaldb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--user", default="iroha")
    ap.add_argument("--cafile", default="server-ca.pem")
    ap.add_argument("--summary-only", action="store_true", help="データは入れず、要約だけ出す")
    a = ap.parse_args()
    # Cloud SQL の証明書の名前は IP アドレスではないので、名前は確かめず、CA だけを確かめる
    conn = journaldb.connect(a.host, a.user, os.environ["DB_PASSWORD"], a.cafile, check_hostname=False, strict=False)
    if not a.summary_only:
        journaldb.seed(conn)
    print(json.dumps(journaldb.summary(conn), ensure_ascii=False))


if __name__ == "__main__":
    main()
