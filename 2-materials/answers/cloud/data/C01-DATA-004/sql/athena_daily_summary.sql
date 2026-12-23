-- 日別・店別・ジャンル別の集計（Iceberg。消して入れ直せる）。${bucket} は自分のバケット
CREATE TABLE IF NOT EXISTS uitho_sakura.daily_summary (
  sale_date date,
  store_id string,
  genre string,
  lines bigint,
  quantity bigint,
  amount bigint
)
PARTITIONED BY (month(sale_date))
LOCATION 's3://${bucket}/curated/daily_summary/'
TBLPROPERTIES ('table_type' = 'ICEBERG', 'format' = 'PARQUET');
