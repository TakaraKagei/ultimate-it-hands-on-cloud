-- 休みの日（その店の全商品が0）を除いた売上
CREATE OR REPLACE VIEW uitho_komorebi.sales_open AS
SELECT s.*
FROM uitho_komorebi.sales AS s
JOIN (
  SELECT date, store_id
  FROM uitho_komorebi.sales
  GROUP BY date, store_id
  HAVING SUM(qty) > 0
) USING (date, store_id);

-- 学習に使う期間（最後の28日を取っておく）
CREATE OR REPLACE VIEW uitho_komorebi.train AS
SELECT * FROM uitho_komorebi.sales_open WHERE date <= '2025-12-03';
