"""RDS の仕訳のデータベースに、練習のデータを入れる（最初からあるファイル）。

使い方：
  curl -so global-bundle.pem https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem
  python seed.py --host <db_endpoint> --secret <db_secret_arn>
パスワードは Secrets Manager から読み、画面にもファイルにも出さない。
"""

import argparse
import json

import boto3

import journaldb


def password_from(secret_arn):
    value = boto3.client("secretsmanager", region_name="ap-northeast-1").get_secret_value(SecretId=secret_arn)
    return json.loads(value["SecretString"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--secret", required=True)
    ap.add_argument("--cafile", default="global-bundle.pem")
    ap.add_argument("--summary-only", action="store_true", help="データは入れず、要約だけ出す")
    a = ap.parse_args()
    cred = password_from(a.secret)
    conn = journaldb.connect(a.host, cred["username"], cred["password"], a.cafile)
    if not a.summary_only:
        journaldb.seed(conn)
    print(json.dumps(journaldb.summary(conn), ensure_ascii=False))


if __name__ == "__main__":
    main()
