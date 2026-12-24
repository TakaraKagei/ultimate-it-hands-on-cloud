-- BigQuery で、チームごとの費用（クレジットを引いたあと）を集計する
SELECT COALESCE(
         (SELECT value FROM UNNEST(labels) WHERE key IN ('team', 'teamname', 'チーム') LIMIT 1),
         '(ラベルなし)') AS team,
       ROUND(SUM(cost + IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) c), 0)), 2) AS usd
FROM uitho_pocket.billing
WHERE invoice.month = '202710'
GROUP BY team
ORDER BY usd DESC;
