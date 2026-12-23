-- 日別・店別・ジャンル別の集計（毎朝のジョブが入れる）
CREATE TABLE IF NOT EXISTS uitho_sakura.daily_summary (
  sale_date DATE NOT NULL,
  store_id STRING NOT NULL,
  genre STRING,
  lines INT64,
  quantity INT64,
  amount INT64
)
PARTITION BY sale_date
CLUSTER BY store_id;
