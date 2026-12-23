-- 分析用の表。営業日でパーティションを分け、よく絞り込む列で並べておく（クラスタ）
CREATE OR REPLACE TABLE uitho_sakura.sales (
  sale_id STRING NOT NULL,
  sold_at TIMESTAMP NOT NULL,   -- 時刻そのもの（内部は UTC）。表示は DATETIME(sold_at, 'Asia/Tokyo')
  sale_date DATE NOT NULL,      -- 営業日（日本時間）。TIMESTAMP で分けると UTC の日付になるので、日付の列を持つ
  store_id STRING NOT NULL,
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
PARTITION BY sale_date
CLUSTER BY store_id, genre
OPTIONS (
  require_partition_filter = TRUE,   -- 日付の条件がないクエリは断る（うっかり全期間を読まない）
  description = 'さくら書店の売上の明細（1行＝1冊）'
);

INSERT INTO uitho_sakura.sales
SELECT
  sale_id,
  TIMESTAMP(sold_at),          -- +09:00 を読んで、正しい時刻にする
  dt,
  store_id, register_no, isbn, genre, quantity, unit_price, discount, amount, payment,
  NULLIF(member_id, '')
FROM uitho_sakura.raw_sales
WHERE dt BETWEEN '2026-01-01' AND '2026-12-22';
