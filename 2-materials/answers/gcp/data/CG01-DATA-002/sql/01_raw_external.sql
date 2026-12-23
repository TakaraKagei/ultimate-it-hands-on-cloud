-- Cloud Storage に届いたままの CSV を、外部テーブルとして見えるようにする（データは移さない）
-- ${bucket} は自分のバケットの名前に置き換える
CREATE OR REPLACE EXTERNAL TABLE uitho_sakura.raw_sales (
  sale_id STRING,
  sold_at STRING,        -- 2026-03-01T10:06:44+09:00
  store_id STRING,
  register_no INT64,
  isbn STRING,
  genre STRING,
  quantity INT64,
  unit_price INT64,
  discount INT64,
  amount INT64,
  payment STRING,
  member_id STRING
)
WITH PARTITION COLUMNS (dt DATE)   -- パスの dt=2026-03-01 を、列として使う
OPTIONS (
  format = 'CSV',
  skip_leading_rows = 1,
  uris = ['gs://${bucket}/raw/sales/*'],
  hive_partition_uri_prefix = 'gs://${bucket}/raw/sales',
  require_hive_partition_filter = TRUE   -- dt の条件がないクエリは断る
);

CREATE OR REPLACE EXTERNAL TABLE uitho_sakura.stores (
  store_id STRING, name STRING, prefecture STRING, size STRING, registers INT64
)
OPTIONS (format = 'CSV', skip_leading_rows = 1, uris = ['gs://${bucket}/raw/master/stores/*']);
