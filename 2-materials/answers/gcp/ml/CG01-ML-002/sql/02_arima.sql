-- 店・商品ごとの時系列を、1つの文でまとめて学習する（15本）
CREATE OR REPLACE MODEL uitho_komorebi.arima
OPTIONS (
  model_type = 'ARIMA_PLUS',
  time_series_timestamp_col = 'date',
  time_series_data_col = 'qty',
  time_series_id_col = ['store_id', 'item'],
  horizon = 28,
  holiday_region = 'JP'
) AS
SELECT date, store_id, item, qty FROM uitho_komorebi.train;
