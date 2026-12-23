---
id: C01-DATA-001
title: 要件と設計：データレイク・ファイル形式・パーティション・読む量
level: クラウド
area: データ分析基盤
required: true
time_min: 150
cost: 無料（設計と見積もりだけ）
clouds: [aws, gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "BigQuery pricing（On-demand compute pricing）"
    url: "https://cloud.google.com/bigquery/pricing"
  - title: "Introduction to partitioned tables（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/partitioned-tables"
  - title: "Amazon Athena pricing"
    url: "https://aws.amazon.com/athena/pricing/"
  - title: "Considerations and limitations for CTAS queries（Athena）"
    url: "https://docs.aws.amazon.com/athena/latest/ug/ctas-insert-into.html"
  - title: "Partition data in Athena"
    url: "https://docs.aws.amazon.com/athena/latest/ug/partitions.html"
---

# 要件と設計：データレイク・ファイル形式・パーティション・読む量

## このページでできるようになること

- 届いたままのデータ（データレイク）と、分析用の表を分ける理由を説明できる
- CSVとParquetの違いと、パーティションで「読む量」が変わる仕組みを説明できる
- 読んだ量で決まる料金を見積もり、何を守るべきかを判断できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `06-data/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `06-data/01-requirements/current_system.md` | 最初からある（いまの集計の手順） |
| `06-data/01-requirements/pricing.yml` | 最初からある（料金と、このデータで測った大きさ） |
| `06-data/data/make_sales.py` | 最初からある（売上のデータを作る。06章で使う） |
| `06-data/01-requirements/design.yml` | 自分で作る（`C01-DATA-001-H1`） |
| `06-data/01-requirements/estimate.yml` | 自分で作る（`C01-DATA-001-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。クラウドには何も作らない |
| かかる時間 | 読む・考える・書くで約2時間半 |

データを作って、中を見ておきましょう。1年分で約450万行・約470MBです。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/06-data/data
python make_sales.py --out out      # 20秒ほど
head -3 out/sales/dt=2026-03-01/store=S001.csv
```

## 案件の場面

!!! case "数万円の請求が怖い"

    **お客さま 竹内さん：** 大きな検索で数万円請求された、という話を聞きました。5年分を入れたら、うちもそうなりませんか？
    **先輩 真壁さん：** 分析のサービスは、読んだ量で料金が決まります。まず、どれだけ読むのかを数えましょう。怖さの正体が分かれば、守り方も決まります。

## まずイメージをつかもう

!!! analogy "例えると"

    データレイクは**倉庫**、分析用の表は**売り場の棚**です。
    - 倉庫には、届いた段ボールをそのまま積む（あとで数え直せる）
    - 棚には、よく売れる順・種類ごとに並べ直す（すぐ取れる）
    - パーティションは、棚の「月ごとの仕切り」。11月の本を探すとき、11月の仕切りだけを見ればよい
    - 列ごとの形式（Parquet）は、「タイトルだけの一覧」「値段だけの一覧」を別に持つこと。値段の合計なら、値段の一覧だけ読めばよい

    **例えが合わないところ：** 倉庫と棚の両方に置くと、本物なら2倍の場所が要ります。クラウドの保存は安く、分析用の表は圧縮されて小さくなります。読む量のほうが、料金に効きます。

```mermaid
flowchart LR
  POS["40店の POS"] -->|"毎晩 CSV"| Raw[("データレイク<br>raw/：届いたまま")]
  Raw -->|"確かめて<br>形を変える"| Cur[("分析用の表<br>Parquet・日付で区切る")]
  Cur --> Sum[("日別の集計")]
  Cur --> An["分析担当<br>（会員キー）"]
  Sum --> St["店長<br>（自分の店）"]
```

## 仕組みを知ろう

### 1. 層を分ける

| 層 | 中身 | 何のため |
|---|---|---|
| raw（データレイク） | 届いたままのCSV | 集計の間違いに気づいたとき、元からやり直せる（R6） |
| curated（分析用の表） | 形をそろえ、列ごとの形式にしたもの | 速く、安く読む（R2） |
| summary（集計） | 日別・店別・ジャンル別の合計 | 毎朝の数字（R1）。店長に見せる（R3） |

いまの`monthly.py`は、毎回`TRUNCATE`してから全部を入れ直しています。元のCSVは、パソコンにコピーしたものしかありません。

### 2. CSVとParquet

CSVは、1行ずつ全部の列が並んでいます。`SUM(amount)`だけを知りたくても、全部の列を読みます。Parquetは、列ごとに分けて、圧縮して保存します。必要な列だけを読めます。

このデータで実際に測った大きさです（1年分）。

| 形 | 大きさ | 1か月の「店別・ジャンル別の合計」で読んだ量 |
|---|---|---|
| CSV（S3） | 450MB・14,240ファイル | 42.8MB（Athena。日付で区切ったとき） |
| Parquet（AthenaのIceberg） | 83MB・15ファイル | 0.76MB（Athena） |
| BigQueryの表 | 530MB（圧縮前の大きさで数える） | 14.1MB（BigQuery） |

BigQueryの料金は、圧縮前の大きさ（論理バイト）で数えます。同じクエリでも、AthenaのParquetより大きな数字になります。料金の単価も違うので、数字だけで比べないようにします。

### 3. パーティションで、読む範囲を決める

日付で区切っておくと、「11月だけ」のクエリは11月の分しか読みません。区切りの列を条件に使わないと、全部を読みます。

| クエリ（CSV・Athena） | 読んだ量 |
|---|---|
| `WHERE dt BETWEEN '2026-11-01' AND '2026-11-30'`（区切りの列） | 42.8MB |
| `WHERE substr(sold_at, 1, 7) = '2026-11'`（ふつうの列） | 451.6MB |

結果は同じでも、読む量は10倍以上です。区切りの列の条件を必須にする設定もあります（BigQueryの`require_partition_filter`）。

!!! warning "時刻の列で区切ると、日付がずれる"

    BigQueryで、`TIMESTAMP`の列でパーティションを分けると、境目はUTCになります。日本時間の0時〜9時の売上は、前の日に入ります。営業時間が10時〜22時なら困りませんが、深夜営業の店ができると集計が合わなくなります。営業日の`DATE`の列（`sale_date`）を作り、それで分けます。

### 4. 区切りの細かさ

細かく分けるほど、読む範囲は狭くなります。ただし、細かすぎると1つのファイルが小さくなり、ファイルを開く手間が増えます。Athenaには、1回の`CREATE TABLE AS`（CTAS）や`INSERT`で作れるパーティションは100まで、という制限もあります。1年分を日ごとに分けると、365で超えます。

| | 区切り | 理由 |
|---|---|---|
| BigQuery | 日（`sale_date`） | 1つの表で1万まで分けられる。小さなファイルの問題がない |
| Athena | 月（`month(sale_date)`） | 1日分は約1.3MBと小さい。100の制限もある |

### 5. 料金は「読んだ量」

| | 単価（東京） | 無料枠 | 最低 |
|---|---|---|---|
| BigQuery（オンデマンド） | 1TiBあたり7.5ドル | 月1TiB | 1クエリ・1テーブルあたり10MB |
| Athena | 1TBあたり5ドル | なし | 1クエリ10MB |

TiBは1,024GiB、TBは1,000GBです。BigQueryは、エラーになったクエリと、キャッシュから返ったクエリには料金がかかりません。Athenaは、取り消したクエリにも、取り消すまでに読んだ分の料金がかかります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>データレイク | 届いたデータを、形を変えずにそのまま貯めておく場所 |
| <span class="term-star">★</span>DWH（データウェアハウス） | 分析のために、形をそろえて貯めたデータと、それを速く読む仕組み |
| <span class="term-star">★</span>パーティション | 表を日付などで区切ること。条件に合う区切りだけを読む |
| ☆列指向の形式（Parquet） | 列ごとに分けて保存する形式。必要な列だけを読める |
| ☆スキャン量 | クエリで読んだデータの量。分析のサービスの料金のもとになる |

!!! question "考えてみよう　`C01-DATA-001-Q1`"

    `current_system.md`の「会員の買い上げ上位100人」のSQLには、日付の条件がありません。

    - 分析用の表で、日付の条件を必須にすると、このSQLはどうなりますか。
    - 「全期間の上位100人」を本当に知りたいとき、どうしますか。読む量を減らす工夫はありますか。

## 自分で書いてみよう　`C01-DATA-001-H1`

**作るファイル：** `06-data/01-requirements/design.yml`

<!-- design:06-data/01-requirements/design.yml -->
**`design.yml`の設計**

1. `layers`：
    - `raw`（`format`・`path`・`keep_years`）
    - `curated`（`format`・`partition_key`・`cluster_keys`）
    - `summary`（`table`・`grain`）
2. `partition`：`key`・`why_not_sold_at`・`gcp_granularity`・`aws_granularity`・`require_filter`。
3. `time`：`sold_at`の型と、営業日をどこから作るか（`business_date_from`）。
4. `access`：
    - `member_id_raw`（会員番号を見てよい人）
    - `analysts`（ほかの分析担当）・`store_managers`
5. `cost_guards`：`gcp`と`aws`のそれぞれの守り。
6. `quality`：`when`・`checks`・`on_failure`。
7. `daily`：`schedule`・`timezone`・`idempotency`・`retry_on_quality_error`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-DATA-001-H1
```

## 自分で書いてみよう　`C01-DATA-001-H2`

**作るファイル：** `06-data/01-requirements/estimate.yml`

<!-- design:06-data/01-requirements/estimate.yml -->
**`estimate.yml`の設計**

1. `assumptions`：
    - 5年、`pricing.yml`の`measured`の大きさ
    - 分析担当3人 × 月20日 × 1日50回
    - 1回に読む量の平均：BigQueryは100MB、Athenaは15MB
2. `storage_gb_5y`：`s3_raw_csv`・`s3_parquet`・`bigquery`。
3. `monthly_cost_usd`：`s3`・`bigquery_storage`・`bigquery_queries`・`athena_queries`。
4. `full_scan_5y_usd`：5年分を全部読むクエリ1回の料金（`athena_raw_csv`・`athena_parquet`・`bigquery`）。
5. `budget`：`jpy_per_month`と、1万円に届くまでの全部読みの回数（`full_scans_to_reach_budget`）。
6. `conclusion`：何を守るべきか。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-DATA-001-H2
```

!!! question "考えてみよう　`C01-DATA-001-Q2`"

    見積もりでは、このチェーンの5年分を、ふつうに使っても月1万円には届きませんでした。

    - それでも、費用の上限の仕組みが要るのはなぜですか。どんな間違いで、読む量が大きく増えますか。
    - 5年後、データが10倍（電子書籍の明細を足す、など）になったら、見積もりのどこが変わりますか。

## Claudeと答え合わせしよう

```text
C01-DATA-001-H1
design.yml を見て、先月の「2店の CSV が届いていなかった」ことが、この設計でどの時点で、どうやって分かるか一緒にたどってください。
```

!!! essential "ここが大事"

    - 届いたままのデータ（raw）と、分析用の表（curated）を分ける。rawがあれば、いつでもやり直せる
    - 料金は読んだ量で決まる。列ごとの形式と、パーティションで読む量を減らす
    - 区切りの列は、営業日（日本時間）の日付で。時刻の列で区切ると、UTCの日付になる
    - 見積もりで「普段の使い方」と「間違い」を分けて考え、間違いに上限を付ける

!!! next "次のレッスン"

    次のレッスンでは、この設計で、BigQueryに外部テーブルと分析用の表を作ります。読む量と、費用の上限を、本物で確かめます。
