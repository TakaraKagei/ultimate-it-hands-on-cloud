---
id: CA01-DATA-002
title: S3＋Athenaで分析する：Glue・パーティション射影・Iceberg
level: クラウド
area: データ分析基盤
required: true
time_min: 180
cost: 1円未満（読む量は合計で約3GB。1TBあたり5ドル）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Use partition projection with Amazon Athena"
    url: "https://docs.aws.amazon.com/athena/latest/ug/partition-projection.html"
  - title: "Supported types for partition projection"
    url: "https://docs.aws.amazon.com/athena/latest/ug/partition-projection-supported-types.html"
  - title: "CREATE TABLE AS（Athena）"
    url: "https://docs.aws.amazon.com/athena/latest/ug/create-table-as.html"
  - title: "Considerations and limitations for CTAS queries（Athena）"
    url: "https://docs.aws.amazon.com/athena/latest/ug/ctas-insert-into.html"
  - title: "Query Apache Iceberg tables（Athena）"
    url: "https://docs.aws.amazon.com/athena/latest/ug/querying-iceberg.html"
  - title: "Use CloudWatch and EventBridge to monitor queries and control costs（Athena workgroups）"
    url: "https://docs.aws.amazon.com/athena/latest/ug/workgroups-setting-control-limits-cloudwatch.html"
  - title: "Amazon Athena pricing"
    url: "https://aws.amazon.com/athena/pricing/"
---

# S3＋Athenaで分析する：Glue・パーティション射影・Iceberg

## このページでできるようになること

- S3のCSVに、Glueのデータカタログで表の定義を付け、AthenaのSQLで読める
- パーティション射影で、毎日増える日付の区切りを、登録せずに使える
- CTASで、CSVからIcebergの表（Parquet）を作り、読む量の違いを測れる
- ワークグループで、結果の置き場所・暗号化・1回に読める量を決められる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/06-data/data/make_sales.py` | 最初からある（売上のデータを作る） |
| `aws/06-data/02-athena/infra/` | 自分で作る（`CA01-DATA-002-H1`） |
| `aws/06-data/02-athena/sql/00_drop_sales.sql`・`01_curate_sales.sql` | 自分で作る（`CA01-DATA-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満。Athenaは1TBあたり5ドル（1クエリ最低10MB）。このレッスンで読むのは合計3GBほど。S3の保存は0.5GBほど |
| かかる時間 | `apply`は1分ほど。アップロードは約1万5千ファイルで2分ほど |
| 作るもの | S3のバケット1つ、Glueのデータベースと表、Athenaのワークグループ2つ |
| 片付け | このレッスンの最後で消す。04・05のレッスンを続けてやるなら、最後にまとめて消してもよい（その日のうちに） |

!!! mydiagram "今回作るアーキテクチャ"

    06章の最初のレッスンで描いた自分の構成図（`aws/06-data/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中の**S3・Glue・Athena**（分析用の表と、上限を決めたワークグループ）です
    - 図の「読む」矢印に、どのパーティションだけを読むかを書きこもう

## 案件の場面

!!! case "設計どおりに作って、読む量を測る"

    **お客さま 石田さん：** 見積もりでは、読む量で料金が決まるんでしたね。本当にその通りになりますか？
    **先輩 真壁さん：** S3に置いて、Athenaで読みます。表の定義（Glue）と、保存の形（Parquet・Iceberg）は、自分で選びます。CSVのままと、Parquetにしたときで、読む量を測って比べましょう。

## まずイメージをつかもう

!!! analogy "例えると"

    Athenaは**図書館の閲覧室**、Glueのデータカタログは**蔵書目録**です。

    - 本（データ）は書庫（S3）にある。目録に「どの棚に、どんな形で」と書いておけば、閲覧室で読める
    - パーティション射影は、「本は日付ごとの棚に、この決まりで並んでいる」という説明書き。棚を1つずつ目録に書かなくてよい
    - ワークグループは閲覧室の部屋。部屋ごとに「1回に借りられる量」や「コピーの置き場所」を決める

    **例えが合わないところ：** 図書館の本は、借りても減りません。Athenaは読んだ量で料金がかかります。目録の決まりが間違っていると、本が見つからないか、余計な棚まで読みます。

```mermaid
flowchart LR
  S3raw[("S3 raw/sales/<br>dt=…/store=….csv")] --- G1["Glue：raw_sales<br>パーティション射影"]
  G1 -->|"CTAS（etl）"| S3cur[("S3 curated/sales/<br>Iceberg・Parquet")]
  S3cur --- G2["Glue：sales"]
  G2 -->|"SQL（analysts）"| R[("athena-results/<br>7日で消す")]
```

## 仕組みを知ろう

### 1. Glueのデータカタログ

Athenaは、S3のファイルを、Glueに登録した表の定義で読みます。定義には、列と型、ファイルの形式、場所を書きます。CSVなら、見出しの1行を飛ばす設定（`skip.header.line.count`）も要ります。

### 2. パーティション射影

`dt=2026-03-01`のようなフォルダが毎日増えます。ふつうは、新しい区切りを表に登録します（`MSCK REPAIR TABLE`など）。パーティション射影は、表の設定に「`dt`は`yyyy-MM-dd`の日付で、毎日1つ」と書いておく方法です。登録の手間がなく、区切りの一覧をGlueから読む必要もなくなります。

```hcl
"projection.enabled"          = "true"
"projection.dt.type"          = "date"
"projection.dt.format"        = "yyyy-MM-dd"
"projection.dt.range"         = "2021-01-01,NOW"
"projection.dt.interval"      = "1"
"projection.dt.interval.unit" = "DAYS"
"storage.location.template"   = "s3://…/raw/sales/dt=$${dt}/"
```

`NOW`は、今日（UTCで計算）までです。未来の日付のフォルダは読みません。Terraformの中では、`${dt}`を`$${dt}`と書きます。

### 3. CTASとIceberg

`CREATE TABLE … AS SELECT`（CTAS）で、クエリの結果を新しい表として保存できます。形式をParquetにし、区切りを決めます。

| 形 | 作ったもの | 大きさ・ファイル数 | 後から日ごとに入れ直す |
|---|---|---|---|
| ふつうのParquet（`partitioned_by`） | 月ごとのフォルダ | 107MB・348ファイル | できない（`DELETE`がない） |
| Iceberg（`table_type = 'ICEBERG'`） | 月ごとの区切り | 83MB・15ファイル | できる（`DELETE`・`MERGE`） |

両方を作って測りました。Icebergは、表の中身の一覧（メタデータ）を自分で持つ形式です。行の削除や更新、ファイルのまとめ直しができます。04のレッスンで、毎朝「その日を消してから入れる」ために使います。

!!! warning "時刻の変換で、9時間ずれた"

    `CAST(from_iso8601_timestamp(sold_at) AT TIME ZONE 'Asia/Tokyo' AS timestamp)`で変換すると、`10:06`の売上が`01:06`になりました（UTCの時刻）。日本時間のまま持つには、`date_parse(substr(sold_at, 1, 19), '%Y-%m-%dT%H:%i:%s')`で、時刻帯の部分を除いて読みます。

### 4. ワークグループ

| ワークグループ | 使う人 | 設定 |
|---|---|---|
| `analysts` | 分析担当 | 設定を強制（結果の置き場所と暗号化を変えさせない）、1回の上限1GiB |
| `etl` | 加工の係（CTAS） | 強制しない。上限10GiB |

加工の係を分けたのは、実際に試して断られたからです。設定を強制するワークグループで、保存先（`external_location`）を書いたCTASを流すと、次のエラーになりました。

```text
The Create Table As Select query failed because it was submitted with an 'external_location'
property to an Athena Workgroup that enforces a centralized output location for all queries.
```

1回の上限を超えたクエリは、途中で取り消されます。取り消すまでに読んだ分の料金はかかります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>データカタログ | どこに、どんな形のデータがあるかを書いた目録。Athenaは、これを見てS3を読む |
| <span class="term-star">★</span>CTAS | クエリの結果を、新しい表として保存するSQL（`CREATE TABLE AS SELECT`） |
| ☆パーティション射影 | 区切りの決まりを表の設定に書き、1つずつ登録せずに使う方法 |
| ☆Iceberg | 表の中身の一覧を自分で持つ、開かれた表の形式。行の削除や更新ができる |
| ☆ワークグループ | Athenaのクエリをまとめる単位。結果の置き場所や、読む量の上限を決める |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/lake.tf`に、売上のファイルをSQLで調べるための仕組み（データレイク）を書きます。

- バケットとGlueのデータベース：ファイルの置き場所と、表をまとめる入れ物を作る
- `raw_sales`・`stores`・`books`の表：S3のファイルを、Athenaから表として読めるようにする
- ワークグループ`analysts`・`etl`：クエリの結果の置き場所と、1回に読める量の上限を決める

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | replace：文字を置きかえる | Glueのデータベースの名前で、`-`を`_`にする |
| 2 | dynamic：ブロックを、くり返して作る | `raw_sales`などの表で、列の`columns`ブロックをリストから作る |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/06-data
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/06-data
```

### 1. replace：文字を置きかえる

**目的：** 名前は`uitho-sakura`のように`-`でそろえていますが、Glueのデータベースの名前には`-`を使えません。同じ名前から、`-`を`_`に置きかえた名前を作ります。

`replace(文字列, さがす文字, 置きかえる文字)`は、文字を置きかえる関数です。Glueのデータベースの名前には`-`を使えないので、`_`に置きかえます。

```console
$ terraform console
> replace("uitho-bookstore", "-", "_")
"uitho_bookstore"
> exit
```

### 2. dynamic：ブロックを、くり返して作る

**目的：** 表には、列の数だけ`columns`のブロックが要ります。10個も同じ形を書き並べずに、列の名前と型のリストから作ります。

`for_each`は、リソースを丸ごとくり返しました。`dynamic "ブロックの名前" { … }`は、リソースの**中のブロック**を、リストの数だけくり返して作ります。`content { … }`の中に1つ分を書き、`ブロックの名前.value`で、今の要素を使います。

```hcl title="一般形"
dynamic "ブロックの名前" {
  for_each = リスト
  content {
    引数 = ブロックの名前.value   # 今の要素
  }
}
```

次の2つは、同じ意味です。列が多いときに、表（`locals`のリスト）から作れます。

```hcl
# 1つずつ書く
columns {
  name = "sale_id"
  type = "string"
}
columns {
  name = "store_id"
  type = "string"
}
```

```hcl
# dynamic で、リストから作る
locals {
  sales_columns = [
    { name = "sale_id", type = "string" },
    { name = "store_id", type = "string" },
  ]
}

dynamic "columns" {
  for_each = local.sales_columns
  content {
    name = columns.value.name
    type = columns.value.type
  }
}
```

要素がリスト（`["sale_id", "string"]`）なら、`columns.value[0]`・`columns.value[1]`のように、番号で取り出します。

## 自分で書いてみよう　`CA01-DATA-002-H1`

**作るファイル：** `aws/06-data/02-athena/infra/`（`versions.tf`・`backend.tf`・`providers.tf`・`variables.tf`・`lake.tf`）

<!-- design:aws/06-data/02-athena/infra/lake.tf -->
**`lake.tf`の設計**

1. バケット`uitho-sakura-lake-<suffix>`：公開のブロック（4つとも）、`athena-results/`は7日で消す。
2. Glueのデータベース`uitho_sakura`。
3. `raw_sales`の表：
    - 12の列（`sold_at`は文字のまま）、パーティションの列`dt`
    - CSV（`LazySimpleSerDe`・`field.delim = ","`）、`skip.header.line.count = "1"`
    - パーティション射影（上の7つの設定）
4. `stores`と`books`の表（`raw/master/stores/`・`raw/master/books/`）。
5. ワークグループ`analysts`（強制する・上限・結果の暗号化）と`etl`（強制しない・上限）。
6. 出力：`bucket`・`database`・`workgroup`・`etl_workgroup`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DATA-002-H1
cd aws/06-data/02-athena/infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
SUFFIX=$(openssl rand -hex 3); echo $SUFFIX    # メモしておく
terraform apply -var suffix=$SUFFIX
B=$(terraform output -raw bucket)
cd ../../data/out
aws s3 sync . s3://$B/raw/ --exclude "master/*"
aws s3 cp master/stores.csv s3://$B/raw/master/stores/stores.csv
aws s3 cp master/books.csv s3://$B/raw/master/books/books.csv
```

## 自分で書いてみよう　`CA01-DATA-002-H2`

**作るファイル：** `aws/06-data/02-athena/sql/00_drop_sales.sql`と`sql/01_curate_sales.sql`

<!-- design:aws/06-data/02-athena/sql/01_curate_sales.sql -->
**`01_curate_sales.sql`の設計**

1. `CREATE TABLE uitho_sakura.sales WITH (…) AS SELECT …`。
2. `WITH`：
    - `table_type = 'ICEBERG'`・`is_external = false`
    - `location`（`s3://${bucket}/curated/sales/`）・`format = 'PARQUET'`・`write_compression`
    - `partitioning = ARRAY['month(sale_date)']`
3. `SELECT`：
    - `sold_at`は`date_parse(substr(sold_at, 1, 19), …)`
    - `CAST(dt AS date) AS sale_date`、`NULLIF(member_id, '')`
    - `WHERE dt BETWEEN …`で、入れる範囲を決める
4. `00_drop_sales.sql`：`DROP TABLE IF EXISTS uitho_sakura.sales`（Icebergの表は、消すとファイルも消える）。
<!-- /design -->

```bash title="一般形"
aws athena start-query-execution --work-group ワークグループ --query-string "SQL"   # クエリを流す（番号だけがすぐ返る）
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DATA-002-H2
cd aws/06-data/02-athena
aws athena start-query-execution --work-group uitho-sakura-etl \
  --query-string "$(sed "s/\${bucket}/$B/" sql/01_curate_sales.sql)"
```

結果は、コンソールのAthenaの「最近のクエリ」か、`aws athena get-query-execution`で確かめます。

### 確かめる

実際に流した結果です（`analysts`のワークグループ）。

| クエリ | 読んだ量 | 時間 |
|---|---|---|
| CSV：11月の店別・ジャンル別（`dt`の条件） | 42.82MB | 1.5秒 |
| CSV：同じ（`substr(sold_at, 1, 7) = '2026-11'`） | 451.56MB | 4.2秒 |
| Iceberg：11月の店別・ジャンル別（`sale_date`の条件） | 0.76MB | 0.6秒 |
| Iceberg：1年分のジャンル別 | 7.95MB | 2.4秒 |
| Iceberg：11月の`SELECT *` | 7.88MB | 3.0秒 |
| Iceberg：11月・1店 | 0.76MB | 0.8秒 |
| Iceberg：会員の買い上げ上位3人（1年分） | 17.86MB | 2.0秒 |
| Iceberg：`year(sold_at) = 2026 AND month(sold_at) = 11` | 29.62MB | 0.9秒 |
| 上限を100MiBにして、CSVの1年分を数える | 104.86MBで取り消し | 3.8秒 |

分かったこと：

- Parquetは、必要な列だけを圧縮して読むので、CSVの50分の1ほどになった
- 区切りに使っていない`sold_at`で絞ると、全部の月を読む（29.62MB）。`sale_date`の条件を書く
- 小さなクエリでも、料金は最低10MB分。0.76MBのクエリも10MB分の料金になる
- 取り消されたクエリにも、104.86MB分の料金がかかった

料金で考えると、0.76MBのクエリでも最低の10MB分で、0.00005ドル（1円の100分の1以下）です。読む量の差が料金に効いてくるのは、データが大きくなったときや、くり返し流すときです。

!!! question "考えてみよう　`CA01-DATA-002-Q1`"

    分析担当の1人が、`analysts`のワークグループで、CTASで自分用の表を作ろうとしてエラーになりました。「`etl`のワークグループを使わせてほしい」と言っています。

    - そのまま使わせると、何が困りますか（結果の置き場所、暗号化、上限、だれが作った表か）。
    - 分析担当が自分用の表を作りたいとき、どう応えますか。

## Claudeと答え合わせしよう

```text
CA01-DATA-002-H1
lake.tf を見て、明日（新しい日付）の CSV が届いたとき、何もしなくても raw_sales で読める理由を一緒にたどってください。
```

!!! essential "ここが大事"

    - Athenaは、Glueの表の定義でS3を読む。毎日増える区切りは、パーティション射影で登録せずに使える
    - 分析用の表はCTASでParquetに。Icebergにすると、ファイルが少なく、後から日ごとに入れ直せる
    - ワークグループで、結果の置き場所・暗号化・1回の上限を決める。加工の係と分析担当は分ける
    - 区切りに使った列で絞る。時刻の変換は、試して確かめる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `raw_sales`が0行 | `storage.location.template`のパスと、`projection.dt.range`の範囲。未来の日付は読まない |
| 数字の列が`NULL`になる | 見出しの行を飛ばしているか（`skip.header.line.count`） |
| CTASで`external_location`のエラー | 設定を強制するワークグループで流していないか。`etl`で流す |
| CTASが区切りの数でエラーになる | 1回で作る区切りが100を超えていないか。日ごとでなく月ごとに |
| `DROP TABLE`してもS3にファイルが残る | ふつうの外部テーブルは、消してもデータが残る。Icebergの表（`is_external = false`）は消える |

## 片付け

04・05のレッスンを続けてやらないなら、ここで消します。

```bash title="一般形"
aws glue get-databases [--query '取り出す式']   # データカタログのデータベースの一覧
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/06-data/02-athena/infra
terraform destroy -var suffix=メモした値
aws s3 ls | grep uitho-sakura          # 何も出ないこと
aws glue get-databases --query 'DatabaseList[].Name'   # uitho_sakura がないこと
```

`terraform destroy`は、Glueのデータベース（中のCTASの表も）と、バケット（中のファイルも）を消します。

!!! next "次のレッスン"

    次のレッスンでは、毎朝6時に前日の分を確かめて集計する仕組みを、両方のクラウドで作ります。届いていない店や、数字の合わない店を、集計の前に見つけます。
