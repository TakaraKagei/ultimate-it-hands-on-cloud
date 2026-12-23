-- 見せる相手ごとに、データセットを分ける。元の表（uitho_sakura）には、会員番号を見てよい2人だけが入れる
CREATE SCHEMA IF NOT EXISTS uitho_sakura_analytics OPTIONS (location = 'asia-northeast1');
CREATE SCHEMA IF NOT EXISTS uitho_sakura_store OPTIONS (location = 'asia-northeast1');

-- 分析担当（3人）用：会員番号の代わりに、たどれない別の値（会員キー）を出す
-- 同じ会員は同じキーになるので、「リピーターの数」は数えられる。秘密の文字（salt）がないと、会員番号に戻せない
CREATE OR REPLACE VIEW uitho_sakura_analytics.sales AS
SELECT
  sale_id, sold_at, sale_date, store_id, register_no, isbn, genre,
  quantity, unit_price, discount, amount, payment,
  IF(member_id IS NULL, NULL,
     TO_HEX(SHA256(CONCAT((SELECT salt FROM uitho_sakura.secrets), member_id)))) AS member_key
FROM uitho_sakura.sales;

-- 店長（40人）用：自分の店の行だけ。だれがどの店かは、対応表で決める（店長が替わっても、表を直すだけ）
CREATE OR REPLACE VIEW uitho_sakura_store.daily_summary AS
SELECT d.*
FROM uitho_sakura.daily_summary AS d
JOIN uitho_sakura.store_managers AS m
  ON d.store_id = m.store_id
WHERE m.principal = SESSION_USER();
