"""BigQuery と Cloud Storage で、照合用の CSV を読み、集計を流す。"""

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


def yesterday_jst():
    return (dt.datetime.now(dt.timezone(dt.timedelta(hours=9))) - dt.timedelta(days=1)).date()
