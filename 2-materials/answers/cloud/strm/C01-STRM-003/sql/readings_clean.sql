-- 重複を除いたビュー（同じ機械・同じ番号・同じ測った時刻は1回だけ）。使うときは dt で絞る
-- seq は再起動で1に戻るので measured_at も入れる。dt を入れると、使う側の dt の条件が表まで届く
CREATE OR REPLACE VIEW uitho_hinata.readings_clean AS
SELECT device_id, house_id, seq, measured_at, temp_c, humidity, co2_ppm, soil_moisture, battery_v, dt, house
FROM (
  SELECT r.*,
         row_number() OVER (PARTITION BY device_id, seq, measured_at, dt ORDER BY measured_at) AS rn
  FROM uitho_hinata.readings AS r
)
WHERE rn = 1
