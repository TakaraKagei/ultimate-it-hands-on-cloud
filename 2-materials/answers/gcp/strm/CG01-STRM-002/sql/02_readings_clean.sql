-- 重複を除いたビュー。同じ機械の同じ番号（device_id, seq）は、1回だけ数える
-- Pub/Sub は「少なくとも1回」届ける。センサーも送り直す。だから message_id ではなく、中身の番号で見分ける
-- 送り直しでも measured_at は同じ。PARTITION BY に入れると、使う側の measured_at の絞り込みが表まで届く
CREATE OR REPLACE VIEW uitho_hinata.readings_clean AS
SELECT * EXCEPT (rn)
FROM (
  SELECT
    r.*,
    TIMESTAMP_DIFF(publish_time, measured_at, SECOND) AS delay_s,   -- 測ってから届くまで
    ROW_NUMBER() OVER (PARTITION BY device_id, seq, measured_at ORDER BY publish_time) AS rn
  FROM uitho_hinata.readings AS r
)
WHERE rn = 1;
