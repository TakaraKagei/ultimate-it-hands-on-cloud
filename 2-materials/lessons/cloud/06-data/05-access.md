---
id: C01-DATA-005
title: データの権限を設計する：承認済みビュー・会員キー・表ごとの権限
level: クラウド
area: データ分析基盤
required: true
time_min: 180
cost: 無料枠の中（BigQuery）・1円未満（Athena）
clouds: [aws, gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Authorized views（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/authorized-views"
  - title: "Introduction to row-level security（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/row-level-security-intro"
  - title: "JOBS view（BigQuery INFORMATION_SCHEMA）"
    url: "https://cloud.google.com/bigquery/docs/information-schema-jobs"
  - title: "Fine-grained access to databases and tables in the AWS Glue Data Catalog（Athena）"
    url: "https://docs.aws.amazon.com/athena/latest/ug/fine-grained-access-to-glue-resources.html"
  - title: "Data filtering and cell-level security in Lake Formation"
    url: "https://docs.aws.amazon.com/lake-formation/latest/dg/data-filters-about.html"
---

# データの権限を設計する：承認済みビュー・会員キー・表ごとの権限

## このページでできるようになること

- 見る人ごとにデータセットを分け、承認済みビューで「元の表は見せずに、ビューだけ見せる」を作れる
- 会員番号の代わりに、秘密の文字を混ぜたハッシュ（会員キー）を見せる設計ができる
- 対応表と`SESSION_USER()`で、店長に自分の店の行だけを見せられる
- AWSで、IAMだけを使って表ごとに権限を分け、その限界を説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `06-data/05-access/sql/bq_tables.sql`・`bq_views.sql`・`grant_gcp.sh`・`authorize_views.py` | 自分で作る（`C01-DATA-005-H1`） |
| `06-data/05-access/cleanup_gcp.sh` | 自分で作る |
| `06-data/05-access/sql/athena_pseudo.sql`・`infra/` | 自分で作る（`C01-DATA-005-H2`） |

02〜04のレッスンのデータ（BigQueryの`uitho_sakura`、S3とAthenaの表、日別の集計）が、残っている前提です。

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | BigQueryは無料枠の中。Athenaは1円未満（会員キーの表を作るのに約85MB読む） |
| かかる時間 | 1時間ほど（試しに使う「見る人」のサービスアカウントを作り、なりすまして確かめる） |
| 作るもの | Google Cloud：データセット2つ、ビュー2つ、表2つ、試験用のサービスアカウント2つ。AWS：IAMのロール1つ、Icebergの表2つ |

## 案件の場面

!!! case "会員番号を共有フォルダに置いてしまった"

    **お客さま 竹内さん：** 前に、会員番号の入った表を、全員が見られる共有フォルダに置いてしまいました。今度は、仕組みで防ぎたいです。
    **先輩 真壁さん：** 見る人ごとに「窓」を作りましょう。元の表には、会員番号を見てよい2人しか入れません。分析担当には会員番号の代わりのキーを、店長には自分の店だけを、窓から見せます。

## まずイメージをつかもう

!!! analogy "例えると"

    承認済みビューは、**金庫室の受付の窓口**です。
    - 金庫室（元のデータセット）には、許された2人しか入れない
    - 窓口の係（ビュー）は、金庫室に入る許可を持っている。客の代わりに中から取ってきて、見せてよい部分だけを渡す
    - 窓口は客ごとに分ける。店長の窓口では、名札（`SESSION_USER()`）を見て、その店の書類だけを渡す

    **例えが合わないところ：** 本物の窓口の係は、客の顔を見て臨機応変に判断します。ビューは、書いたSQLのとおりにしか動きません。ビューのSQLに抜けがあれば、そのまま見えてしまいます。

```mermaid
flowchart LR
  subgraph raw["uitho_sakura（2人だけ）"]
    S[("sales<br>会員番号あり")]
    D[("daily_summary")]
    M[("store_managers<br>secrets")]
  end
  subgraph an["uitho_sakura_analytics"]
    V1["ビュー sales<br>会員キー"]
  end
  subgraph st["uitho_sakura_store"]
    V2["ビュー daily_summary<br>自分の店だけ"]
  end
  S --> V1
  M --> V1
  D --> V2
  M --> V2
  A["分析担当（3人）"] --> V1
  K["店長（40人）"] --> V2
```

## 仕組みを知ろう

### 1. 承認済みビュー

ふつうのビューは、見る人が元の表の権限も持っていないと読めません。承認済みビューは、ビューそのものに元のデータセットを読む許可を与えます。見る人には、ビューのデータセットの閲覧（`bigquery.dataViewer`）と、クエリを流す権限（プロジェクトの`bigquery.jobUser`）だけを付けます。元のデータセットの権限は付けません。

承認は、元のデータセットのアクセスの一覧に、ビューを足して行います。コンソールでは、元のデータセットの「共有」→「ビューを承認」です。このレッスンでは、`bq show`で一覧を取り出し、ビューを足して`bq update`で戻す小さなスクリプトにしました。

### 2. 会員キー

会員番号をそのままハッシュにすると、会員番号は「M＋7桁」なので、1,000万通りを試せば戻せます。秘密の文字（salt）を混ぜてからハッシュにします。saltは元のデータセットの表に置き、分析担当には見せません。同じ会員は同じキーになるので、「11月に2日以上来た会員」は数えられます。

### 3. 店長に自分の店だけ

| 方法 | 書き方 | 向いているとき |
|---|---|---|
| 行レベルのセキュリティ | `CREATE ROW ACCESS POLICY … GRANT TO (…) FILTER USING (store_id = 'S001')`を店ごとに | 人数が少なく、条件が単純 |
| 対応表とビュー | 対応表（だれ・どの店）と`SESSION_USER()`で絞るビュー | 人が入れ替わる。40店を1つのビューで |

店長は異動します。対応表なら、表の1行を直すだけです。このレッスンでは、対応表とビューにしました。

### 4. AWS：IAMで表ごとに分ける

AthenaはGlueの表の定義と、S3のファイルの両方を読みます。IAMで、見てよい表（`glue:GetTable`の対象）と、そのファイルの場所（`s3:GetObject`の対象）だけを許します。会員番号のある表とは別に、会員キーの表（`sales_pseudo`）をCTASで作って見せます。

IAMでできるのは「表ごと」までです。行ごと・列ごとに分けるには、Lake Formationのデータフィルターを使います。Lake Formationは、データレイクの管理者や、新しいデータベースの既定の権限など、アカウント全体の設定を変えます。この講座では、ほかのものが入っているアカウントを使っているので、Lake Formationの設定は変えません。案件で、分析専用のアカウントを使えるなら、Lake Formationを検討します。

### 5. だれが見たかを残す

BigQueryでは、`INFORMATION_SCHEMA.JOBS_BY_PROJECT`で、だれが、どの表を読むクエリを流したかが分かります。断られたクエリも、`accessDenied`として残ります。AWSでは、AthenaのクエリはCloudTrailに記録されます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>承認済みビュー | 元のデータセットを読む許可を与えたビュー。見る人は、元の表の権限なしにビューを読める |
| <span class="term-star">★</span>仮名化 | 個人を直接表す値を、別の値に置き換えること。元の値と結びつける情報（salt）は別に守る |
| ☆salt | ハッシュの前に混ぜる秘密の文字。総当たりで元の値に戻すことを防ぐ |
| ☆行レベルのセキュリティ | 見る人によって、表の中の見える行を変える仕組み |

!!! question "考えてみよう　`C01-DATA-005-Q1`"

    分析担当の1人が、会員キーごとの買い上げを見ていて「この会員キーの人に、お礼のクーポンを送りたい」と言いました。

    - 分析担当は、会員キーから会員番号に戻せますか。戻せるのはだれですか。
    - この依頼に、どう応えますか。会員番号を見てよい2人と、どう役割を分けますか。

## 自分で書いてみよう　`C01-DATA-005-H1`

**作るファイル：** `06-data/05-access/sql/bq_tables.sql`・`sql/bq_views.sql`・`grant_gcp.sh`・`authorize_views.py`

<!-- design:06-data/05-access/sql/bq_views.sql -->
**BigQueryの権限の設計**

1. `bq_tables.sql`：
    - 元のデータセットに、対応表`store_managers`（`principal`・`store_id`）と、`secrets`（`salt`）
    - `salt`は、まだなければ1行だけ入れる（`GENERATE_UUID()`のハッシュ）
2. `bq_views.sql`：
    - データセット`uitho_sakura_analytics`と`uitho_sakura_store`（東京）
    - `uitho_sakura_analytics.sales`：会員番号の代わりに`member_key`（`TO_HEX(SHA256(CONCAT(salt, member_id)))`）。`SELECT *`にしない
    - `uitho_sakura_store.daily_summary`：対応表と結合し、`principal = SESSION_USER()`で絞る
3. `authorize_views.py`：元のデータセットのアクセスの一覧に、`{"view": {…}}`を足して`bq update`。すでにあれば足さない。
4. `grant_gcp.sh`：表とビューを作り、承認し、`GRANT … ON SCHEMA`でビューのデータセットの`dataViewer`と、プロジェクトの`jobUser`を付ける。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-DATA-005-H1
```

試験用に、「見る人」のサービスアカウントを2つ作り、なりすまして確かめます（自分のアカウントに、そのサービスアカウントの`iam.serviceAccountTokenCreator`を付けます）。

```bash
cd 06-data/05-access
P=自分のプロジェクトID
gcloud iam service-accounts create uitho-sakura-analyst
gcloud iam service-accounts create uitho-sakura-s001
for sa in uitho-sakura-analyst uitho-sakura-s001; do
  gcloud iam service-accounts add-iam-policy-binding $sa@$P.iam.gserviceaccount.com \
    --member "user:$(gcloud config get account)" --role roles/iam.serviceAccountTokenCreator
done
PROJECT_ID=$P ANALYSTS=serviceAccount:uitho-sakura-analyst@$P.iam.gserviceaccount.com \
  STORE_MANAGERS=serviceAccount:uitho-sakura-s001@$P.iam.gserviceaccount.com bash grant_gcp.sh
bq query --use_legacy_sql=false \
  "INSERT INTO uitho_sakura.store_managers VALUES ('uitho-sakura-s001@$P.iam.gserviceaccount.com', 'S001')"
```

なりすましてクエリを流すには、REST APIを使うのが確実です。`gcloud auth print-access-token --impersonate-service-account=…`でトークンをもらいます。そのトークンで、`bigquery/v2/projects/…/queries`にPOSTします。

## 自分で書いてみよう　`C01-DATA-005-H2`

**作るファイル：** `06-data/05-access/sql/athena_pseudo.sql`と`infra/`（`versions.tf`・`backend.tf`・`providers.tf`・`main.tf`）

<!-- design:06-data/05-access/infra/main.tf -->
**AWSの権限の設計**

1. `athena_pseudo.sql`（`etl`のワークグループで流す）：
    - `secrets`：`restricted/secrets/`のIcebergの表に、saltを1行（`uuid()`のハッシュ）
    - `sales_pseudo`：`curated/sales_pseudo/`のIcebergの表。`member_key = to_hex(sha256(to_utf8(salt || member_id)))`。会員番号の列は出さない
2. `main.tf`：
    - `locals.tables`に、見せる表とファイルの場所（`sales_pseudo`・`daily_summary`・`stores`・`books`）
    - ロール`uitho-sakura-analyst`（同じアカウントから引き受ける）
    - ポリシー：`analysts`のワークグループだけ。`locals.tables`の表だけ（`glue:GetTable`ほか）
    - そのファイルの場所だけ（`s3:GetObject`）と、`athena-results/`の読み書き
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-DATA-005-H2
cd 06-data/05-access/infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform apply -var suffix=03の値
```

ロールを引き受けて確かめます（`aws sts assume-role`で一時的な認証情報をもらい、環境変数に入れてから`aws athena start-query-execution`）。

### 確かめる

実際に試した結果です。

**BigQuery（分析担当のサービスアカウント）**

| クエリ | 結果 |
|---|---|
| 元の表`uitho_sakura.sales` | `Access Denied` |
| ビュー：11月3日の行数・会員キーのある行・会員キーの種類 | 11,340行・4,774・4,603 |
| ビューから`member_id`を選ぶ | `Unrecognized name: member_id` |
| `uitho_sakura.secrets` | `Access Denied` |
| ビュー：11月に2日以上来た会員 | 56,867人のうち47,297人 |
| 店長のビュー | `Access Denied` |

**BigQuery（S001の店長のサービスアカウント）**

| クエリ | 結果 |
|---|---|
| 店長のビュー：店ごとの行数 | S001だけ・16行（2日 × 8ジャンル） |
| 分析担当のビュー | `Access Denied` |
| 元の`daily_summary` | `Access Denied` |

`INFORMATION_SCHEMA.JOBS_BY_PROJECT`には、断られたクエリも`accessDenied`として残りました。ビュー経由のクエリでは、読んだ表として、元の表（`uitho_sakura.sales`・`uitho_sakura.secrets`）が記録されました。

**AWS（分析担当のロール）**

| クエリ | 結果 |
|---|---|
| `sales_pseudo`：11月3日の行数・会員キーのある行・会員キーの種類 | 11,340行・4,774・4,603（BigQueryと同じ） |
| `sales`・`secrets`・`raw_sales` | `TABLE_NOT_FOUND`（権限がない表は「ない」と見える） |
| `sales_pseudo`と`stores`の結合 | 成功 |
| `etl`のワークグループで流す | `AccessDeniedException` |
| S3の`raw/sales/…`を直接読む | 403 |

権限のない表が「存在しない」と出るのは、Glueの表の定義を読めないからです。エラーの文だけでは、権限の問題だと分かりにくいので、問い合わせの対応に覚えておきます。

!!! question "考えてみよう　`C01-DATA-005-Q2`"

    来年、店長が自分の店の「会員の買い上げ上位10人」を見たい、と言い出しました。

    - いまの`uitho_sakura_store`に、何を足せば応えられますか。会員番号・会員キーのどちらを見せますか。
    - AWSで同じことをするには、IAMだけでできますか。何が要りますか。

## Claudeと答え合わせしよう

```text
C01-DATA-005-H1
bq_views.sql と grant_gcp.sh を見て、新しく来た店長（まだ対応表にいない人）が店長のビューを読んだら、何が見えるか一緒にたどってください。
```

!!! essential "ここが大事"

    - 元の表には、見てよい人だけ。ほかの人には、承認済みビューのデータセットだけを見せる
    - 会員番号は、saltを混ぜたハッシュ（会員キー）に置き換える。saltは見せない
    - 人が入れ替わる権限は、対応表と`SESSION_USER()`で。表の1行を直すだけにする
    - IAMでできるのは表ごとまで。行・列ごとは、BigQueryのビューや、AWSならLake Formation
    - だれが見たか・断られたかを、記録で確かめられるようにする

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| ビューを読むと`Access Denied` | ビューを、元のデータセットで承認したか。見る人に`jobUser`があるか |
| 店長のビューが0行 | 対応表の`principal`が、`SESSION_USER()`と同じ文字か（サービスアカウントはメールアドレス） |
| Athenaで`TABLE_NOT_FOUND` | 表の名前の間違いか、`glue:GetTable`の権限がないか |
| ロールで、表は見えるのに読めない | その表のファイルの場所（`s3:GetObject`）を許したか。Icebergはメタデータも同じ場所 |

## 片付け

06章で作ったものを、すべて消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/06-data
P=自分のプロジェクトID
(cd 05-access && PROJECT_ID=$P ANALYSTS=serviceAccount:uitho-sakura-analyst@$P.iam.gserviceaccount.com \
  STORE_MANAGERS=serviceAccount:uitho-sakura-s001@$P.iam.gserviceaccount.com bash cleanup_gcp.sh)
for sa in uitho-sakura-analyst uitho-sakura-s001; do
  gcloud iam service-accounts delete $sa@$P.iam.gserviceaccount.com --quiet
done
(cd 05-access/infra && terraform destroy -var suffix=03の値)
(cd 04-daily && PROJECT_ID=$P bash cleanup_gcp.sh)
(cd 04-daily/infra && terraform destroy -var suffix=03の値)
(cd 02-bigquery && PROJECT_ID=$P SUFFIX=02の値 bash cleanup.sh)
(cd 03-athena/infra && terraform destroy -var suffix=03の値)
bq ls; gcloud storage ls; aws s3 ls | grep uitho-sakura
```

最後の3つのコマンドで、`uitho_sakura`のデータセットと、`uitho-sakura`のバケットが残っていないことを確かめます。

!!! next "次の章"

    07章では、ひなた農園の温室のセンサーから届く大量のデータを、流れのまま処理する仕組み（ストリーミング）を作ります。
