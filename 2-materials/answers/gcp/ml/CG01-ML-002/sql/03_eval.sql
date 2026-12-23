-- 28日先までの予測と、取っておいた実際の数を比べる
WITH fc AS (
  SELECT store_id, item, DATE(forecast_timestamp) AS date, forecast_value
  FROM ML.FORECAST(MODEL uitho_komorebi.arima, STRUCT(28 AS horizon))
),
actual AS (
  SELECT * FROM uitho_komorebi.sales_open WHERE date BETWEEN '2025-12-04' AND '2025-12-31'
),
base AS (  -- ベースライン：先週の同じ曜日（休みの日は sales_open にないので、比べる行から外れる）
  SELECT a.date, a.store_id, a.item, b.qty AS base
  FROM actual a JOIN uitho_komorebi.sales_open b
    ON b.store_id = a.store_id AND b.item = a.item AND b.date = DATE_SUB(a.date, INTERVAL 7 DAY)
)
SELECT
  IF(a.date <= '2025-12-10', '1-7日先', '8-28日先') AS span,
  a.item,
  COUNT(*) AS n,
  ROUND(SUM(ABS(a.qty - fc.forecast_value)) / SUM(a.qty) * 100, 1) AS wape_arima,
  ROUND(SUM(ABS(a.qty - base.base)) / SUM(a.qty) * 100, 1) AS wape_base
FROM actual a
JOIN fc USING (store_id, item, date)
JOIN base USING (store_id, item, date)
GROUP BY ROLLUP (span, item)
ORDER BY span, item;
