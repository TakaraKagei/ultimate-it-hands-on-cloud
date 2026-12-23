# いまの集計の仕組み（竹内さんのチームの手順書より）

## 月に一度の手順

1. 本部のファイルサーバーから、その月の CSV（40店 × 約30日 ＝ 約1,200ファイル）をパソコンにコピーする
2. 集計用のスクリプト（`monthly.py`）で、全部を1つの表にまとめ、PostgreSQL（本部のサーバー）に入れ直す
3. PostgreSQL で、決まった10本の SQL を流し、結果を Excel に貼る
4. Excel のグラフを作り直し、役員会の資料にする

## 困っていること（竹内さんの話）

- 月末から資料ができるまで3日かかる。毎朝見たい、という要望には応えられない
- 5年分を入れたら、PostgreSQL の検索が数十分かかるようになり、3年分に減らした
- 先月、2店の CSV が届いていなかったのに気づかず、少ない売上のまま役員会に出してしまった
- 会員番号の入った表を、全員が見られる共有フォルダに置いてしまったことがある

## monthly.py（抜粋）

```python
rows = []
for path in glob.glob("sales/**/*.csv", recursive=True):
    with open(path, encoding="utf-8") as f:
        rows += list(csv.DictReader(f))
cur.execute("TRUNCATE sales")
cur.executemany("INSERT INTO sales VALUES (%(sale_id)s, %(sold_at)s, ...)", rows)
```

## よく流す SQL（10本のうち2本）

```sql
-- 店別・ジャンル別の月の売上
SELECT store_id, genre, SUM(amount) FROM sales
WHERE sold_at >= '2026-11-01' AND sold_at < '2026-12-01'
GROUP BY store_id, genre;

-- 会員の買い上げ上位100人
SELECT member_id, SUM(amount) AS total FROM sales
WHERE member_id <> '' GROUP BY member_id ORDER BY total DESC LIMIT 100;
```
