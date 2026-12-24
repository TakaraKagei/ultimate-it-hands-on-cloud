-- Athena で、チームごとの費用を集計する（表記ゆれも読み替える）
SELECT COALESCE(json_extract_scalar(resource_tags, '$.user_team'),
                json_extract_scalar(resource_tags, '$.user_Team'),
                json_extract_scalar(resource_tags, '$["user_チーム"]'),
                '(タグなし)') AS team,
       ROUND(SUM(CAST(line_item_unblended_cost AS double)), 2) AS usd
FROM uitho_pocket.cur
WHERE billing_period = '2027-10'
GROUP BY 1
ORDER BY 2 DESC;
