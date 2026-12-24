"""仕訳のデータベースにつなぎ、練習のデータを入れ、中身の要約を出す（最初からあるファイル。14章で使う）。"""

import hashlib
import random
import ssl
from datetime import date, timedelta

import pg8000.native

ACCOUNTS = ["現金", "普通預金", "売上高", "仕入高", "旅費交通費", "通信費", "消耗品費", "支払手数料"]


def connect(host, user, password, cafile, database="journal", check_hostname=True, strict=True):
    """TLS でつなぐ。cafile はサーバーの証明書を確かめるための CA の証明書。

    strict=False：Python 3.13 からの厳しい確かめ（VERIFY_X509_STRICT）だけを外す。
    Cloud SQL の CA の証明書は、この確かめに通らない（CA が正しいかは、そのまま確かめる）。
    """
    ctx = ssl.create_default_context(cafile=cafile)
    ctx.check_hostname = check_hostname
    if not strict:
        ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return pg8000.native.Connection(user, host=host, database=database, password=password,
                                    ssl_context=ctx, timeout=10)


def seed(conn, companies=40, per_company=50, seed_value=2027):
    """練習の仕訳を入れる。同じ seed_value なら、いつも同じ中身になる。"""
    conn.run("""CREATE TABLE IF NOT EXISTS journal_entries (
        id SERIAL PRIMARY KEY, company_id INT NOT NULL, entry_date DATE NOT NULL,
        account TEXT NOT NULL, amount INT NOT NULL, memo TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now())""")
    rnd = random.Random(seed_value)
    start = date(2027, 4, 1)
    for c in range(1, companies + 1):
        for _ in range(per_company):
            conn.run("INSERT INTO journal_entries (company_id, entry_date, account, amount, memo) "
                     "VALUES (:c, :d, :a, :m, :t)",
                     c=c, d=start + timedelta(days=rnd.randrange(240)), a=rnd.choice(ACCOUNTS),
                     m=rnd.randrange(100, 500000), t=f"練習 {c}-{rnd.randrange(10000)}")


def summary(conn):
    """行数・中身のハッシュ・最後に入れた時刻。戻したデータが同じかを比べるのに使う。"""
    rows = conn.run("SELECT id, company_id, entry_date, account, amount, memo FROM journal_entries ORDER BY id")
    digest = hashlib.sha256("\n".join("|".join(map(str, r)) for r in rows).encode()).hexdigest()[:16]
    last = conn.run("SELECT max(created_at) FROM journal_entries")[0][0]
    return {"rows": len(rows), "sha256_16": digest, "last_created_at": last.isoformat() if last else None}
