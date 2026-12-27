---
id: CG01-DATA-002
title: BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限
level: クラウド
area: データ分析基盤
required: true
time_min: 180
cost: 無料枠の中（読む量は合計で約2GB、保存は約1GB）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Create Cloud Storage external tables（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/external-data-cloud-storage"
  - title: "Introduction to partitioned tables（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/partitioned-tables"
  - title: "Introduction to clustered tables（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/clustered-tables"
  - title: "Estimate and control costs（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/best-practices-costs"
  - title: "Create custom query quotas（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/custom-quotas"
  - title: "BigQuery pricing"
    url: "https://cloud.google.com/bigquery/pricing"
---

# BigQueryで分析する：外部テーブル・パーティション・クラスタ・費用の上限

## このページでできるようになること

- Cloud StorageのCSVを、外部テーブルとしてそのままSQLで読める
- 営業日で区切り、店とジャンルで並べた分析用の表を作れる
- 実行前に読む量を見積もり、上限を超えるクエリを課金なしで止められる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/06-data/data/make_sales.py` | 最初からある（売上のデータを作る） |
| `gcp/06-data/02-bigquery/sql/01_raw_external.sql`・`02_sales.sql` | 自分で作る（`CG01-DATA-002-H1`） |
| `gcp/06-data/02-bigquery/setup.sh`・`cleanup.sh` | 自分で作る（`CG01-DATA-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料枠の中。クエリは月1TiB、保存は月10GiBまで無料。このレッスンで読むのは合計2GBほど |
| かかる時間 | `setup.sh`は1分半ほど（約470MBのアップロードと、表への読み込み） |
| 作るもの | Cloud Storageのバケット、BigQueryのデータセット`uitho_sakura`と表 |
| 片付け | このレッスンの最後で消す。04・05のレッスンを続けてやるなら、最後にまとめて消してもよい（その日のうちに） |

!!! mydiagram "今回作るアーキテクチャ"

    06章の最初のレッスンで描いた自分の構成図（`gcp/06-data/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中の**Cloud Storage と BigQuery**（区切った表と、費用の上限）です
    - 図の「読む」矢印に、どのパーティションだけを読むかを書きこもう

## 案件の場面

!!! case "まずは分析担当に触ってもらう"

    **お客さま 竹内さん：** 分析担当が、BigQueryを試したいと言っています。まず1年分を入れてみてもらえますか。
    **先輩 真壁さん：** 届いたCSVはそのまま残して、外から読めるようにします。分析用の表は別に作り、日付の条件を必須にします。うっかり全部を読めないようにしておけば、安心して触ってもらえます。

## まずイメージをつかもう

!!! analogy "例えると"

    外部テーブルは、**倉庫の段ボールに貼った目録**です。

    - 目録があれば、段ボールを開けずに「何が入っているか」を調べられる（データは移さない）
    - ただし、調べるたびに段ボールを開けて読む。大きな倉庫だと時間もお金もかかる
    - 分析用の表は、売り場の棚に並べ直したもの。日付の仕切りと、店ごとの並びがある

    **例えが合わないところ：** 本物の棚は、並べ方を1つしか選べません。BigQueryも区切り（パーティション）は1つですが、その中の並び（クラスタ）は4つまでの列で決められます。

```mermaid
flowchart LR
  CSV[("Cloud Storage<br>raw/sales/dt=…/store=….csv")] -->|"外部テーブル<br>raw_sales"| Q1["SQL で読む<br>（毎回 CSV を読む）"]
  CSV -->|"INSERT … SELECT"| T[("分析用の表 sales<br>sale_date で区切る<br>store_id・genre で並べる")]
  T --> Q2["SQL で読む<br>（必要な日・列だけ）"]
```

## 仕組みを知ろう

### 1. 外部テーブル

`CREATE EXTERNAL TABLE`で、Cloud Storageのファイルを表として見せます。`dt=2026-03-01`のようなフォルダの名前は、`WITH PARTITION COLUMNS`で列にできます。外部テーブルは、実行前に読む量を見積もれません（ドライランで0と出ました）。実際には、条件に合うCSVを全部読みます。

### 2. 分析用の表

| 設定 | このレッスンの値 | 効果 |
|---|---|---|
| `PARTITION BY` | `sale_date`（DATE） | 日付の条件で、読む日が決まる |
| `CLUSTER BY` | `store_id, genre` | 区切りの中で、店・ジャンルの順に並べる。条件に合うところだけ読めることがある |
| `require_partition_filter` | `TRUE` | 日付の条件がないクエリはエラーになる（料金はかからない） |

時刻は`TIMESTAMP(sold_at)`で読みます。`+09:00`が付いているので、正しい時刻になります。日本時間で表示するときは、`DATETIME(sold_at, 'Asia/Tokyo')`です。

### 3. 費用を守る3つの仕組み

| 仕組み | 範囲 | 超えたとき |
|---|---|---|
| ドライラン（`--dry_run`） | 1回のクエリ | 実行せずに、読む量の見積もりだけを返す |
| `--maximum_bytes_billed` | 1回のクエリ | 見積もりが上限を超えたら、実行せずに失敗する。料金はかからない |
| カスタム割り当て（`QueryUsagePerDay`） | プロジェクトの1日 | その日のクエリが失敗する。上限は「おおよそ」 |

カスタム割り当ては、コンソールの「割り当て」で設定します（Quota Administratorの役割が要ります）。1人ずつには付けられません。

!!! tip "BigQueryのコンソールを見る"

    コンソールのクエリエディタは、SQLを書くと右上に「このクエリを実行すると、○MBが処理されます」と出ます。これがドライランです。ブラウザの操作は、Claude Codeの「Claude in Chrome」の拡張機能を入れると、一緒に確かめられます（00章の準備を参照）。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>外部テーブル | ファイルを移さずに、表として読めるようにしたもの |
| <span class="term-star">★</span>クラスタ | 区切りの中のデータを、指定した列の順に並べておくこと |
| ☆ドライラン | クエリを実行せず、読む量だけを見積もること |
| ☆論理バイト | 圧縮する前の大きさ。BigQueryのオンデマンドの料金は、この大きさで数える |

## 自分で書いてみよう　`CG01-DATA-002-H1`

**作るファイル：** `gcp/06-data/02-bigquery/sql/01_raw_external.sql`と`sql/02_sales.sql`

<!-- design:gcp/06-data/02-bigquery/sql/02_sales.sql -->
**SQLの設計**

1. `01_raw_external.sql`：
    - `uitho_sakura.raw_sales`の外部テーブル。12の列は、`sold_at`も含めて届いたままの型（`STRING`・`INT64`）
    - `WITH PARTITION COLUMNS (dt DATE)`、`uris`・`hive_partition_uri_prefix`（`${bucket}`は`setup.sh`で置き換える）
    - `skip_leading_rows = 1`、`require_hive_partition_filter = TRUE`
    - 店の一覧`uitho_sakura.stores`の外部テーブルも
2. `02_sales.sql`：
    - `uitho_sakura.sales`を、列の型を書いて作る（`sold_at TIMESTAMP`・`sale_date DATE`）
    - `PARTITION BY sale_date`・`CLUSTER BY store_id, genre`・`require_partition_filter = TRUE`
    - `INSERT INTO … SELECT`で、`raw_sales`の`dt`の範囲を読む。`TIMESTAMP(sold_at)`・`NULLIF(member_id, '')`
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DATA-002-H1
```

## 自分で書いてみよう　`CG01-DATA-002-H2`

**作るファイル：** `gcp/06-data/02-bigquery/setup.sh`と`cleanup.sh`

<!-- design:gcp/06-data/02-bigquery/setup.sh -->
**`setup.sh`の設計**

1. `set -euo pipefail`。`PROJECT_ID`・`SUFFIX`・`DATA`（`make_sales.py`の出力）がなければ止める。
2. バケット`uitho-sakura-raw-$SUFFIX`：東京、均一なアクセス制御、公開の防止、印（`project=uitho-cloud`）。
3. `gcloud storage rsync`で`raw/sales/`と`raw/control/`に上げる。店と本の一覧は`raw/master/stores/`・`raw/master/books/`に。
4. データセット`uitho_sakura`を東京に作る（あれば作らない）。
5. 2つのSQLの`${bucket}`を置き換えて、`bq query --use_legacy_sql=false --maximum_bytes_billed=…`で流す。
6. `cleanup.sh`：データセットを中身ごと（`bq rm -r -f -d`）、バケットも消す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DATA-002-H2
cd gcp/06-data/02-bigquery
PROJECT_ID=自分のプロジェクトID SUFFIX=$(openssl rand -hex 3) DATA=../data/out bash setup.sh
```

`SUFFIX`の値は、メモしておきます（片付けと、04・05のレッスンで使います）。

### 確かめる

実際に流した結果です（1年分・4,447,044行）。「見積もり」はドライラン、「料金の対象」は実行後のジョブの値です。

| クエリ | 見積もり | 料金の対象 |
|---|---|---|
| 外部テーブル：11月の店別・ジャンル別の合計 | 0（見積もれない） | 43.0MB |
| 外部テーブル：1年分のジャンル別の合計 | 0（見積もれない） | 448.8MB |
| 外部テーブル：`dt`の条件なし | エラー（条件が必須） | なし |
| 分析用の表：11月の店別・ジャンル別の合計 | 14.1MB | 14.7MB |
| 分析用の表：日付の条件なし | エラー（条件が必須） | なし |
| 分析用の表：1年分のジャンル別の合計 | 121.0MB | 121.6MB |
| 分析用の表：11月の`SELECT * … LIMIT 10` | 50.4MB | 51.4MB |
| 分析用の表：11月・1店（`store_id = 'S001'`） | 14.1MB | 14.7MB |
| 分析用の表：1年・1店 | 147.7MB | 145.8MB |
| 分析用の表：1日・1店 | 0.4MB | 10.5MB（最低10MB） |
| `--maximum_bytes_billed=50000000`で1年分の`SELECT *` | 529.7MB | 実行されず、料金なし |

分かったこと：

- `LIMIT 10`を付けても、読む量は減らない。11月の全部の列を読む（50.4MB）
- 1店に絞っても、読む量はほぼ同じ（14.1MB → 13.8MB）。このデータは1日分の区切りが約1.4MBと小さく、クラスタの効果が出にくい。区切りが大きい表ほど効く
- 1年・1店のほうが、1年・全店より多い。`store_id`の列も読むから
- 小さなクエリでも、1つの表につき10MB分の料金になる

`--maximum_bytes_billed`を超えたクエリは、`Query exceeded limit for bytes billed`で止まりました。

!!! question "考えてみよう　`CG01-DATA-002-Q1`"

    分析担当から「スプレッドシートから、毎朝この表を全部読み込みたい」と相談されました。

    - 全期間を毎朝読むと、1年後・5年後の読む量はどうなりますか。
    - 代わりに、何を読ませますか。分析用の表のどんな設定が、相談に応えるのに役立ちますか。

## Claudeと答え合わせしよう

```text
CG01-DATA-002-H1
02_sales.sql を見て、日本時間の深夜0時15分の売上が、どのパーティションに入るか一緒に確かめてください。
```

!!! essential "ここが大事"

    - 届いたCSVは外部テーブルで読める。ただし毎回全部を読むので、分析用の表を別に作る
    - 区切りは営業日の`DATE`、並びはよく絞り込む列。日付の条件を必須にする
    - ドライランで読む量を見てから流す。`--maximum_bytes_billed`で、超えるクエリを課金なしで止める
    - `LIMIT`では読む量は減らない。減らすのは、日付の条件と、列を選ぶこと

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Cannot query over table … without a filter` | 日付（`dt`・`sale_date`）の条件を書いたか。必須にしてある |
| 外部テーブルの`dt`が`NULL`になる | `hive_partition_uri_prefix`が、`dt=`の1つ上のフォルダか |
| 時刻が9時間ずれる | `DATETIME(sold_at, 'Asia/Tokyo')`で表示しているか |
| データセットが`US`にできた | `bq mk --location asia-northeast1`を付けたか |

## 片付け

04・05のレッスンを続けてやらないなら、ここで消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/06-data/02-bigquery
PROJECT_ID=自分のプロジェクトID SUFFIX=メモした値 bash cleanup.sh
bq ls                       # uitho_sakura がないこと
```

!!! next "次のレッスン"

    次のレッスンでは、毎朝の集計を、Cloud Run jobsとCloud Schedulerで自動にし、品質チェックとやり直せる集計を作ります。
