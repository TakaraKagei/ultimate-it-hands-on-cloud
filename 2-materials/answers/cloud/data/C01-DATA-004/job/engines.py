"""クラウドごとの違い（SQL の方言と、ファイルの読み方）をまとめる。"""

import datetime as dt
import time


class BigQueryEngine:
    def __init__(self, project, dataset, bucket):
        from google.cloud import bigquery, storage
        self.bq, self.gcs, self.bigquery = bigquery.Client(project=project), storage.Client(project=project), bigquery
        self.ds, self.bucket = dataset, bucket

    def _run(self, sql, day):
        cfg = self.bigquery.QueryJobConfig(
            query_parameters=[self.bigquery.ScalarQueryParameter("d", "DATE", day)],
            maximum_bytes_billed=1_000_000_000)  # 1GB を超えるなら、何かがおかしい。課金なしで止める
        return [dict(r) for r in self.bq.query(sql, job_config=cfg).result()]

    def read_control(self, day):
        return self.gcs.bucket(self.bucket).blob(f"raw/control/dt={day}.csv").download_as_text()

    def stores(self):
        return {r["store_id"] for r in self.bq.query(f"SELECT store_id FROM {self.ds}.stores").result()}

    def raw_stats(self, day):
        return self._run(f"""
            SELECT store_id, COUNT(*) AS lines, SUM(amount) AS amount,
                   COUNTIF(amount != quantity * unit_price - discount) AS bad_amount,
                   COUNT(DISTINCT sale_id) AS ids,
                   COUNTIF(SUBSTR(sold_at, 1, 10) != CAST(dt AS STRING)) AS bad_date
            FROM {self.ds}.raw_sales WHERE dt = @d GROUP BY store_id""", day)

    def load_day(self, day):
        # 1つのトランザクションで、その日を消してから入れ直す。何回動いても1日分だけになる
        self._run(f"""
            BEGIN TRANSACTION;
            DELETE FROM {self.ds}.sales WHERE sale_date = @d;
            INSERT INTO {self.ds}.sales
            SELECT sale_id, TIMESTAMP(sold_at), dt, store_id, register_no, isbn, genre,
                   quantity, unit_price, discount, amount, payment, NULLIF(member_id, '')
            FROM {self.ds}.raw_sales WHERE dt = @d;
            DELETE FROM {self.ds}.daily_summary WHERE sale_date = @d;
            INSERT INTO {self.ds}.daily_summary
            SELECT sale_date, store_id, genre, COUNT(*), SUM(quantity), SUM(amount)
            FROM {self.ds}.sales WHERE sale_date = @d GROUP BY sale_date, store_id, genre;
            COMMIT TRANSACTION;""", day)


class AthenaEngine:
    def __init__(self, database, workgroup, bucket):
        import boto3
        self.ath, self.s3 = boto3.client("athena"), boto3.client("s3")
        self.db, self.wg, self.bucket = database, workgroup, bucket

    def _run(self, sql, params=None):
        kw = {"ExecutionParameters": params} if params else {}
        q = self.ath.start_query_execution(QueryString=sql, WorkGroup=self.wg,
                                           QueryExecutionContext={"Database": self.db}, **kw)["QueryExecutionId"]
        while True:
            st = self.ath.get_query_execution(QueryExecutionId=q)["QueryExecution"]["Status"]
            if st["State"] in ("SUCCEEDED", "FAILED", "CANCELLED"):
                break
            time.sleep(1)
        if st["State"] != "SUCCEEDED":
            raise RuntimeError(f"Athena のクエリが失敗：{st.get('StateChangeReason')}")
        rows = []
        for page in self.ath.get_paginator("get_query_results").paginate(QueryExecutionId=q):
            rows += [[c.get("VarCharValue") for c in r["Data"]] for r in page["ResultSet"]["Rows"]]
        if not rows:
            return []
        head, *body = rows
        return [dict(zip(head, r)) for r in body]

    def read_control(self, day):
        return self.s3.get_object(Bucket=self.bucket, Key=f"raw/control/dt={day}.csv")["Body"].read().decode()

    def stores(self):
        return {r["store_id"] for r in self._run("SELECT store_id FROM stores")}

    def raw_stats(self, day):
        return self._run("""
            SELECT store_id, count(*) AS lines, sum(amount) AS amount,
                   count_if(amount <> quantity * unit_price - discount) AS bad_amount,
                   count(DISTINCT sale_id) AS ids,
                   count_if(substr(sold_at, 1, 10) <> dt) AS bad_date
            FROM raw_sales WHERE dt = ? GROUP BY store_id""", [f"'{day}'"])

    def load_day(self, day):
        # Athena では複数の文を1つのトランザクションにできない。消して入れる順にし、途中で落ちても再実行で直る
        d = [f"'{day}'"]
        self._run("DELETE FROM sales WHERE sale_date = CAST(? AS date)", d)
        self._run("""
            INSERT INTO sales
            SELECT sale_id, date_parse(substr(sold_at, 1, 19), '%Y-%m-%dT%H:%i:%s'), CAST(dt AS date),
                   store_id, register_no, isbn, genre, quantity, unit_price, discount, amount, payment,
                   NULLIF(member_id, '')
            FROM raw_sales WHERE dt = ?""", d)
        self._run("DELETE FROM daily_summary WHERE sale_date = CAST(? AS date)", d)
        self._run("""
            INSERT INTO daily_summary
            SELECT sale_date, store_id, genre, count(*), sum(quantity), sum(amount)
            FROM sales WHERE sale_date = CAST(? AS date) GROUP BY sale_date, store_id, genre""", d)


def yesterday_jst():
    return (dt.datetime.now(dt.timezone(dt.timedelta(hours=9))) - dt.timedelta(days=1)).date()
