-- 届いたままの CSV（raw_sales）から、分析しやすい表（sales）を作る
-- Iceberg 形式の Parquet。あとから、日ごとに消して入れ直せる（04のレッスンの毎朝の集計で使う）
-- ${bucket} は自分のバケットの名前に置き換える。etl のワークグループで流す
CREATE TABLE uitho_sakura.sales
WITH (
  table_type        = 'ICEBERG',
  is_external       = false,
  location          = 's3://${bucket}/curated/sales/',
  format            = 'PARQUET',
  write_compression = 'SNAPPY',
  partitioning      = ARRAY['month(sale_date)']   -- 月ごとに分ける。日付の条件で、読む月が決まる
) AS
SELECT
  sale_id,
  -- 日本時間のまま、時刻帯なしの timestamp に。from_iso8601_timestamp を CAST すると UTC の時刻になる（試して確かめた）
  date_parse(substr(sold_at, 1, 19), '%Y-%m-%dT%H:%i:%s') AS sold_at,
  CAST(dt AS date)      AS sale_date,   -- 営業日（日本時間）。POS のファイルの日付
  store_id,
  register_no,
  isbn,
  genre,
  quantity,
  unit_price,
  discount,
  amount,
  payment,
  NULLIF(member_id, '') AS member_id    -- 空の文字を NULL に
FROM uitho_sakura.raw_sales
WHERE dt BETWEEN '2026-01-01' AND '2026-12-22';
