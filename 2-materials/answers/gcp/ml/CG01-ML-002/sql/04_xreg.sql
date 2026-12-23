-- 気温・雨・祝日も使う（外から与える説明の値＝回帰の変数）
CREATE OR REPLACE MODEL uitho_komorebi.arima_xreg
OPTIONS (
  model_type = 'ARIMA_PLUS_XREG',
  time_series_timestamp_col = 'date',
  time_series_data_col = 'qty',
  time_series_id_col = ['store_id', 'item'],
  horizon = 28,
  holiday_region = 'JP'
) AS
SELECT date, store_id, item, qty, temp_max, rain_mm, is_holiday FROM uitho_komorebi.train;
