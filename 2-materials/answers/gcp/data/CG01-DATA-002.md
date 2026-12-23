---
lesson: CG01-DATA-002
checked: 2026-12-23
---

# CG01-DATA-002 模範解答・答え合わせ観点

## CG01-DATA-002-H1

### 模範解答

`2-materials/answers/gcp/data/CG01-DATA-002/sql/01_raw_external.sql`と`sql/02_sales.sql`。

### 確認ポイント

- 外部テーブルに`WITH PARTITION COLUMNS (dt DATE)`・`hive_partition_uri_prefix`・`skip_leading_rows = 1`・`require_hive_partition_filter = TRUE`
- 分析用の表が`PARTITION BY sale_date`・`CLUSTER BY store_id, genre`・`require_partition_filter = TRUE`
- `sold_at`は`TIMESTAMP(sold_at)`で読み、`sale_date`は`dt`から作る
- 空の会員番号を`NULLIF`で`NULL`に
- `raw_sales`から読むときに`dt`の範囲を書き、列を並べて書く

### よくある誤解

- `PARTITION BY TIMESTAMP_TRUNC(sold_at, DAY)`でよい → 境目がUTCになる。営業日の`DATE`の列で分ける
- `sold_at`を`DATETIME`で持てば解決 → 日本時間のまま持つと、ほかの国の時刻と比べるときに困る。時刻そのものは`TIMESTAMP`、営業日は別の列

### 理解を深める追加質問

- 深夜2時まで営業する店ができたら、`sale_date`はPOSのファイルの日付のままでよいですか。

## CG01-DATA-002-H2

### 模範解答

`2-materials/answers/gcp/data/CG01-DATA-002/setup.sh`と`cleanup.sh`。

### 確認ポイント

- `set -euo pipefail`と、必要な値の確認
- バケットは東京・均一なアクセス制御・公開の防止・印
- データセットを東京に作る
- クエリに`--maximum_bytes_billed`
- 片付けでデータセットを中身ごと、バケットも消す

### よくある誤解

- データセットの場所は後から変えられる → 変えられない。作り直しになる。外部テーブルのバケットとも場所をそろえる

### 理解を深める追加質問

- `setup.sh`を2回動かすと、`sales`の行はどうなりますか（`CREATE OR REPLACE`と`INSERT`の組み合わせ）。

## CG01-DATA-002-Q1

### 模範解答

- 全期間を毎朝読むと：
  - 1年後は約530MB、5年後は約2.65GBを毎朝読む。毎朝なので月20〜30回。5年後で月80GBほど
  - 料金は無料枠の中に収まるが、読み込みに時間がかかり、スプレッドシートの行数の上限にも当たる
- 代わりに読ませるもの：
  - 毎朝の集計の結果（日別・店別・ジャンル別の`daily_summary`）。1日あたり40店×8ジャンル＝320行
  - どうしても明細が要るなら、前日の分だけ（`sale_date = 前日`）。日付の区切りで、1日分（約1.4MB）しか読まない
  - `require_partition_filter`があるので、全期間を読む設定にするとエラーで気づける

### 必ず押さえる観点

- 「全部読む」の代わりに、集計の表か、前日の区切りだけを読ませる
- 費用だけでなく、時間と行数の上限も考える

### よくある誤解

- 無料枠に収まるなら問題ない → 遅さ・上限・将来の増加で困る

### 理解を深める追加質問

- スプレッドシートから BigQuery を読む方法（コネクテッドシート）では、だれの権限でクエリが流れますか。
