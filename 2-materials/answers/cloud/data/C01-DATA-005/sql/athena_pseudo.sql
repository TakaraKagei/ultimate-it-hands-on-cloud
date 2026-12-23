-- 分析担当（3人）用の表。会員番号の代わりに、会員キー（秘密の文字を混ぜたハッシュ）を持つ
-- ${bucket} は自分のバケット。etl のワークグループで流す

-- 1) 秘密の文字（salt）を1つ作り、だれにも見せない表に入れる（最初の1回だけ）
CREATE TABLE IF NOT EXISTS uitho_sakura.secrets
WITH (table_type = 'ICEBERG', is_external = false, location = 's3://${bucket}/restricted/secrets/')
AS SELECT to_hex(sha256(to_utf8(CAST(uuid() AS varchar)))) AS salt;

-- 2) 会員番号を会員キーに置き換えた表（作り直すときは DROP してから）
CREATE TABLE uitho_sakura.sales_pseudo
WITH (table_type = 'ICEBERG', is_external = false, location = 's3://${bucket}/curated/sales_pseudo/',
      format = 'PARQUET', partitioning = ARRAY['month(sale_date)'])
AS
SELECT s.sale_id, s.sold_at, s.sale_date, s.store_id, s.register_no, s.isbn, s.genre,
       s.quantity, s.unit_price, s.discount, s.amount, s.payment,
       IF(s.member_id IS NULL, NULL, to_hex(sha256(to_utf8(k.salt || s.member_id)))) AS member_key
FROM uitho_sakura.sales AS s CROSS JOIN uitho_sakura.secrets AS k;
