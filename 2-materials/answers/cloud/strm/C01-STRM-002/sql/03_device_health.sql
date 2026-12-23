-- センサーごとの健康診断（朝の一覧に使う）。直近の @hours 時間を見る
-- 止まっている（silent_s が大きい）・遅れて届く（p95_delay_s）・時計が進んでいる（ahead_s）を1行にまとめる
DECLARE hours INT64 DEFAULT 24;

SELECT
  device_id,
  ANY_VALUE(house_id) AS house_id,
  COUNT(*) AS readings,
  MAX(measured_at) AS last_seen,
  TIMESTAMP_DIFF(CURRENT_TIMESTAMP(), MAX(measured_at), SECOND) AS silent_s,
  APPROX_QUANTILES(delay_s, 100)[OFFSET(95)] AS p95_delay_s,
  GREATEST(0, -MIN(delay_s)) AS ahead_s,          -- 届く前に測っている＝時計が進んでいる
  ROUND(MIN(battery_v), 2) AS min_battery_v
FROM uitho_hinata.readings_clean
WHERE measured_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL hours HOUR)
GROUP BY device_id
ORDER BY silent_s DESC, p95_delay_s DESC;
