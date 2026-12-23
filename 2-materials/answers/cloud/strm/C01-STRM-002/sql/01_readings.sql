-- センサーの値を、届いたまま貯める表（Pub/Sub の BigQuery サブスクリプションが書き込む）
CREATE SCHEMA IF NOT EXISTS uitho_hinata OPTIONS (location = 'asia-northeast1');

CREATE TABLE IF NOT EXISTS uitho_hinata.readings (
  device_id STRING NOT NULL,
  house_id STRING NOT NULL,
  seq INT64 NOT NULL,
  measured_at TIMESTAMP NOT NULL,   -- 測った時刻（イベント時刻）。+09:00 付きの文字を、そのまま書き込める
  temp_c FLOAT64,
  humidity FLOAT64,
  co2_ppm INT64,
  soil_moisture FLOAT64,
  battery_v FLOAT64,
  -- write_metadata で、Pub/Sub が足す列
  subscription_name STRING,
  message_id STRING,
  publish_time TIMESTAMP,           -- Pub/Sub が受け取った時刻（処理の時刻）
  attributes STRING
)
PARTITION BY DATE(measured_at)      -- 測った日で区切る（UTC の日付。時刻の範囲で絞って使う）
CLUSTER BY house_id, device_id
OPTIONS (
  require_partition_filter = TRUE,
  partition_expiration_days = 730   -- 2年を過ぎた日の区切りは、自動で消える
);
