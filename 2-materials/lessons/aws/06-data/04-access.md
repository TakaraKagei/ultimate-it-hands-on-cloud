---
id: CA01-DATA-004
title: データの権限を設計する：会員キー・表ごとの権限
level: クラウド
area: データ分析基盤
required: true
time_min: 180
cost: 1円未満（会員キーの表を作るのに約85MB読む）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Fine-grained access to databases and tables in the AWS Glue Data Catalog（Athena）"
    url: "https://docs.aws.amazon.com/athena/latest/ug/fine-grained-access-to-glue-resources.html"
  - title: "Data filtering and cell-level security in Lake Formation"
    url: "https://docs.aws.amazon.com/lake-formation/latest/dg/data-filters-about.html"
  - title: "Logging Amazon Athena API calls with AWS CloudTrail"
    url: "https://docs.aws.amazon.com/athena/latest/ug/monitor-with-cloudtrail.html"
---

# データの権限を設計する：会員キー・表ごとの権限

## このページでできるようになること

- 見る人ごとに、読める表と、そのファイルの場所を、IAMで分けられる
- 会員番号の代わりに、秘密の文字を混ぜたハッシュ（会員キー）の表を作れる
- IAMでできること（表ごと）と、できないこと（行・列ごと）を説明できる
- だれが、どの表を読んだかを、記録で確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/06-data/04-access/sql/athena_pseudo.sql` | 自分で作る（`CA01-DATA-004-H1`） |
| `aws/06-data/04-access/infra/` | 自分で作る（`CA01-DATA-004-H2`） |

02・03のレッスンのデータ（S3とAthenaの表、日別の集計）が、残っている前提です。

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満（会員キーの表を作るのに約85MB読む） |
| かかる時間 | 1時間ほど（分析担当のロールを作り、引き受けて確かめる） |
| 作るもの | IAMのロール1つ、Icebergの表2つ |

!!! mydiagram "今回作るアーキテクチャ"

    06章の最初のレッスンで描いた自分の構成図（`aws/06-data/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の「分析担当」と「店長」の矢印の先で、見てよい範囲を決めます
    - 図の各矢印に、だれがどの列・どの行を見られるかを書きこもう

## 案件の場面

!!! case "会員番号を共有フォルダに置いてしまった"

    **お客さま 竹内さん：** 前に、会員番号の入った表を、全員が見られる共有フォルダに置いてしまいました。今度は、仕組みで防ぎたいです。
    **先輩 真壁さん：** 見る人ごとに「窓」を作りましょう。元の表には、会員番号を見てよい2人しか入れません。分析担当には会員番号の代わりのキーを、店長には自分の店だけを、窓から見せます。

## まずイメージをつかもう

!!! analogy "例えると"

    表ごとの権限は、**書庫の鍵**です。

    - 会員番号のある書類（`sales`）と、秘密の文字（`secrets`）の棚には、許された2人の鍵でしか入れない
    - 分析担当には、会員番号を会員キーに書き換えた写し（`sales_pseudo`）の棚の鍵だけを渡す
    - 棚の目録（Glueの表の定義）と、棚そのもの（S3のファイル）の両方に鍵がある。片方だけでは読めない

    **例えが合わないところ：** 本物の書庫なら、棚の中の1冊だけを見せることもできます。IAMの鍵は棚（表）ごとです。棚の中の行や列を分けるには、別の仕組み（Lake Formation）が要ります。

```mermaid
flowchart LR
  subgraph hidden["2人だけ"]
    S[("sales<br>会員番号あり")]
    K[("secrets<br>restricted/")]
  end
  subgraph shown["分析担当に見せる"]
    P[("sales_pseudo<br>会員キー")]
    D[("daily_summary")]
  end
  S --> P
  K --> P
  A["分析担当のロール<br>analysts のワークグループ"] --> P
  A --> D
```

## 仕組みを知ろう

### 1. IAMで表ごとに分ける

AthenaはGlueの表の定義と、S3のファイルの両方を読みます。IAMで、見てよい表（`glue:GetTable`の対象）と、そのファイルの場所（`s3:GetObject`の対象）だけを許します。

| 許すもの | 対象 |
|---|---|
| ワークグループ | `uitho-sakura-analysts`だけ（読む量の上限が付いたもの） |
| Glueの表 | `sales_pseudo`・`daily_summary`・`stores`・`books` |
| S3のファイル | その表の場所と、`athena-results/`（クエリの結果） |

会員番号のある`sales`、届いたままの`raw_sales`、秘密の文字の`secrets`は許しません。許していない表は、Athenaからは「ない」（`TABLE_NOT_FOUND`）と見えます。

### 2. 会員キー

会員番号をそのままハッシュにすると、会員番号は「M＋7桁」なので、1,000万通りを試せば戻せます。秘密の文字（salt）を混ぜてからハッシュにします。saltは`restricted/`の場所の表に置き、分析担当には見せません。同じ会員は同じキーになるので、「11月に2日以上来た会員」は数えられます。

会員キーの表は、CTASで作ります。会員番号の列は出しません。

### 3. IAMでできないこと

IAMでできるのは「表ごと」までです。行ごと（店長には自分の店だけ）・列ごとに分けるには、Lake Formationのデータフィルターを使います。

Lake Formationは、データレイクの管理者や、新しいデータベースの既定の権限など、アカウント全体の設定を変えます。この講座では、ほかのものが入っているアカウントを使っているので、Lake Formationの設定は変えません。案件で、分析専用のアカウントを使えるなら、Lake Formationを検討します。

店長に自分の店だけを見せたいときは、IAMだけなら店ごとに表を分けるしかありません。40店なら40の表と権限になり、店が増えるたびに増えます。

### 4. だれが見たかを残す

AthenaのAPIの呼び出し（`StartQueryExecution`など）は、CloudTrailに記録されます。だれが、どのワークグループで、いつクエリを流したかが分かります。どの表を読んだかは、クエリの履歴（`GetQueryExecution`の`Query`）で確かめます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>仮名化 | 個人を直接表す値を、別の値に置き換えること。元の値と結びつける情報（salt）は別に守る |
| <span class="term-star">★</span>最小権限 | 仕事に要るものだけを許すこと。表・ファイルの場所・ワークグループを絞る |
| ☆salt | ハッシュの前に混ぜる秘密の文字。総当たりで元の値に戻すことを防ぐ |
| ☆Lake Formation | データレイクの表に、行・列ごとの権限を付けられる仕組み |

!!! question "考えてみよう　`CA01-DATA-004-Q1`"

    分析担当の1人が、会員キーごとの買い上げを見ていて「この会員キーの人に、お礼のクーポンを送りたい」と言いました。

    - 分析担当は、会員キーから会員番号に戻せますか。戻せるのはだれですか。
    - この依頼に、どう応えますか。会員番号を見てよい2人と、どう役割を分けますか。

## 自分で書いてみよう　`CA01-DATA-004-H1`

**作るファイル：** `aws/06-data/04-access/sql/athena_pseudo.sql`

<!-- design:aws/06-data/04-access/sql/athena_pseudo.sql -->
**`athena_pseudo.sql`の設計**（`etl`のワークグループで流す）

1. `secrets`：`restricted/secrets/`のIcebergの表に、saltを1行（`uuid()`のハッシュ）。すでにあれば作らない。
2. `sales_pseudo`：`curated/sales_pseudo/`のIcebergの表（月ごとに区切る）。
    - `member_key = to_hex(sha256(to_utf8(salt || member_id)))`（会員番号が空なら空）
    - 会員番号の列は出さない
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DATA-004-H1
```

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/main.tf`に、分析する人が、決めた表だけを読めるロールを書きます。`locals.tables`に表の名前とファイルの場所をまとめ、そこからポリシーに書くARNを作ります。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | keys と values | `locals.tables`から、表の名前とファイルの場所を取り出す |
| 2 | for式：リストの1つ1つを、別の値に変える | ポリシーで、表のARNとファイルの場所のARNを並べる |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/06-data
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/06-data
```

### 1. keys と values

**目的：** ポリシーには、表のARNと、ファイルの場所のARNの両方が要ります。`locals.tables`の1つのマップから、表の名前（キー）と場所（値）を別々に取り出します。

`keys(マップ)`はキーのリスト、`values(マップ)`は値のリストを返します（キーの順に並びます）。

```hcl title="aws/try/06-data/main.tf"
locals {
  tables = {
    sales  = "curated/sales/"
    stores = "raw/stores/"
  }
}
```

```console
$ terraform console
> keys(local.tables)
[
  "sales",
  "stores",
]
> values(local.tables)
[
  "curated/sales/",
  "raw/stores/",
]
> exit
```

### 2. for式：リストの1つ1つを、別の値に変える

**目的：** 表を1つ足すたびに、ポリシーのARNを手で書き足すと、書き忘れが起きます。`locals.tables`のキーや値から、ARNのリストを作ります。

`[for 名前 in リスト : 式]`は、リストの要素を1つずつ取り出して、式の値を並べたリストを作ります（Pythonのリスト内包表記`[式 for 名前 in リスト]`と同じ考え方です）。設計では、表の名前から、ポリシーに書くARNのリストを作ります。

```console
$ terraform console
> [for t in keys(local.tables) : "arn:aws:glue:ap-northeast-1:111122223333:table/bookstore/${t}"]
[
  "arn:aws:glue:ap-northeast-1:111122223333:table/bookstore/sales",
  "arn:aws:glue:ap-northeast-1:111122223333:table/bookstore/stores",
]
> [for p in values(local.tables) : "arn:aws:s3:::uitho-lake/${p}*"]
[
  "arn:aws:s3:::uitho-lake/curated/sales/*",
  "arn:aws:s3:::uitho-lake/raw/stores/*",
]
> exit
```

## 自分で書いてみよう　`CA01-DATA-004-H2`

**作るファイル：** `aws/06-data/04-access/infra/`（`versions.tf`・`backend.tf`・`providers.tf`・`main.tf`）

<!-- design:aws/06-data/04-access/infra/main.tf -->
**`main.tf`の設計**

1. `locals.tables`に、見せる表とファイルの場所（`sales_pseudo`・`daily_summary`・`stores`・`books`）。
2. ロール`uitho-sakura-analyst`（同じアカウントから引き受ける）。
3. ポリシー：
    - `analysts`のワークグループだけ（`athena:StartQueryExecution`ほか）
    - `locals.tables`の表だけ（`glue:GetTable`ほか）。データベースとカタログの読み取り
    - そのファイルの場所だけ（`s3:GetObject`）と、`athena-results/`の読み書き
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DATA-004-H2
cd aws/06-data/04-access/infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform apply -var suffix=02の値
```

ロールを引き受けて確かめます（`aws sts assume-role`で一時的な認証情報をもらい、環境変数に入れてから`aws athena start-query-execution`）。

### 確かめる

実際に試した結果です。

**分析担当のロール**

| クエリ | 結果 |
|---|---|
| `sales_pseudo`：11月3日の行数・会員キーのある行・会員キーの種類 | 11,340行・4,774・4,603 |
| `sales`・`secrets`・`raw_sales` | `TABLE_NOT_FOUND`（権限がない表は「ない」と見える） |
| `sales_pseudo`と`stores`の結合 | 成功 |
| `etl`のワークグループで流す | `AccessDeniedException` |
| S3の`raw/sales/…`を直接読む | 403 |

権限のない表が「存在しない」と出るのは、Glueの表の定義を読めないからです。エラーの文だけでは、権限の問題だと分かりにくいので、問い合わせの対応に覚えておきます。

!!! question "考えてみよう　`CA01-DATA-004-Q2`"

    来年、店長が自分の店の「会員の買い上げ上位10人」を見たい、と言い出しました。

    - 会員番号・会員キーのどちらを見せますか。それはなぜですか。
    - IAMだけで作るとしたら、どうなりますか。Lake Formationを使うと、何が変わりますか。

## Claudeと答え合わせしよう

```text
CA01-DATA-004-H2
infra/main.tf のポリシーを見て、分析担当が会員番号のある表やファイルに届く道が残っていないか、一緒にたどってください。
```

!!! essential "ここが大事"

    - 表の定義（Glue）とファイルの場所（S3）の両方を、見てよいものだけ許す
    - 会員番号は、saltを混ぜたハッシュ（会員キー）に置き換えた表で見せる。saltは見せない
    - IAMでできるのは表ごとまで。行・列ごとは、Lake Formationのデータフィルター
    - だれがクエリを流したかを、CloudTrailで確かめられるようにする

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Athenaで`TABLE_NOT_FOUND` | 表の名前の間違いか、`glue:GetTable`の権限がないか |
| ロールで、表は見えるのに読めない | その表のファイルの場所（`s3:GetObject`）を許したか。Icebergはメタデータも同じ場所 |
| `AccessDeniedException`（ワークグループ） | `analysts`のワークグループを指定して流したか |
| 会員キーの表が古い | `sales_pseudo`は作った時点の写し。新しい日を足す手順が要る |

## 片付け

06章で作ったものを、すべて消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/06-data
(cd 04-access/infra && terraform destroy -var suffix=02の値)
(cd 03-daily/infra && terraform destroy -var suffix=02の値)
(cd 02-athena/infra && terraform destroy -var suffix=02の値)
aws s3 ls | grep uitho-sakura
```

最後のコマンドで、`uitho-sakura`のバケットが残っていないことを確かめます。Glueのコンソールでも、`uitho_sakura`のデータベースが残っていないことを見ます。

!!! next "次の章"

    07章では、ひなた農園の温室のセンサーから届く大量のデータを、流れのまま処理する仕組み（ストリーミング）を作ります。
