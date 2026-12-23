-- 気温の予報が、日によって -3〜+3℃ 外れたとする
WITH fc AS (
  SELECT store_id, item, DATE(forecast_timestamp) AS date, forecast_value
  FROM ML.FORECAST(
    MODEL uitho_komorebi.arima_xreg,
    STRUCT(28 AS horizon),
    (SELECT date, store_id, item, temp_max + (MOD(ABS(FARM_FINGERPRINT(CAST(date AS STRING))), 7) - 3) AS temp_max, rain_mm, is_holiday
     FROM uitho_komorebi.sales_open WHERE date BETWEEN '2025-12-04' AND '2025-12-31'))
),
actual AS (
  SELECT * FROM uitho_komorebi.sales_open WHERE date BETWEEN '2025-12-04' AND '2025-12-31'
)
SELECT
  IF(a.date <= '2025-12-10', '1-7日先', '8-28日先') AS span,
  a.item,
  COUNT(*) AS n,
  ROUND(SUM(ABS(a.qty - fc.forecast_value)) / SUM(a.qty) * 100, 1) AS wape_xreg
FROM actual a JOIN fc USING (store_id, item, date)
GROUP BY ROLLUP (span, item)
ORDER BY span, item;
