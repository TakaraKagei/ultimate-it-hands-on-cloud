---
id: CA01-COST-001
title: 請求を読み、タグを設計する：チームごとの費用と、共通の費用の配り方
level: クラウド
area: 費用の最適化
required: true
time_min: 180
cost: 約1円（Cost Explorer の API を1回 $0.01、Athena で数KBを読む）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Organizing and tracking costs using AWS cost allocation tags"
    url: "https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/cost-alloc-tags.html"
  - title: "AWS Data Exports（CUR 2.0）"
    url: "https://docs.aws.amazon.com/cur/latest/userguide/what-is-data-exports.html"
  - title: "AWS Cost Explorer pricing"
    url: "https://aws.amazon.com/aws-cost-management/aws-cost-explorer/pricing/"
  - title: "Amazon Athena：JSON の関数"
    url: "https://docs.aws.amazon.com/athena/latest/ug/extracting-data-from-JSON.html"
---

# 請求を読み、タグを設計する：チームごとの費用と、共通の費用の配り方

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 請求の明細から、何にいくらかかっているかを読み取れる
- チーム・環境・担当者のタグを決め、付け忘れを防ぐ仕組みを選べる
- 共通の費用とタグのない費用を、使った割合で配れる
- 明細を、PythonとAthenaのSQLの両方で集計し、結果を比べられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/15-cost/01-billing/hearing.md` | 最初からある（ヒアリングのメモ） |
| `aws/15-cost/data/cur_2027-10.csv` | 最初からある（10月の明細。CUR 2.0に似せた練習のデータ） |
| `aws/15-cost/01-billing/tagging.yml` | 自分で作る（`CA01-COST-001-H1`） |
| `aws/15-cost/01-billing/cost_report.py` | 自分で作る（`CA01-COST-001-H2`） |
| `aws/15-cost/01-billing/architecture.drawio` | 自分で描く（`CA01-COST-001-D1`） |

## 案件の場面

!!! case "なぜ34万円になったのか、だれも説明できません"

    **CTO 田中さん：** 先月まで18万円くらいだったのに、10月は34万円でした。投資家にも、チームごとの費用を聞かれて答えられなくて。
    **データ担当 伊藤さん：** Cost Explorerは見ているんですが、サービスごとの合計しか分からないんです。
    **先輩 真壁さん：** まず明細を、チームごとに分けて読もう。分けられないものが多いなら、それが最初の問題だ。

`hearing.md`を読んでから進みます。

## まず想像で構成図を描こう　`CA01-COST-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `aws/15-cost/01-billing/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「AWS」と検索し、「AWS 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py aws/15-cost/01-billing/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、AWSの構成図を描こう。次の流れが、図から読み取れるようにします。

    - リソースに付けたタグ（ラベル）を手がかりに、請求の明細を書き出すまで
    - 書き出した明細を SQL とスクリプトで集計し、チームごとのレポートにするまで
    - 予算を超えそうなときに、チームのリーダーに知らせる仕組み

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. すべての**リソース**に、タグ（team・env・owner）を付ける。**Terraform**のdefault_tagsで、作るときに付ける
    2. 請求の管理画面で、3つのタグをコスト配分タグとして有効にする
    3. **Data Exports**（CUR 2.0）で、請求の明細を**S3**に書き出す
    4. **Athena**のSQLと**cost_report.py**で、明細をチームごとに集計する。共通の費用とタグのない費用は、チームの直接の費用の割合で配る
    5. **チームごとのレポート**を、**チームのリーダー**に渡す。タグのない費用は5%以下を目標にする
    6. **Budgets**で、全体（月27万円）と機械学習の開発（月8万円）の予算を決め、50%・80%・100%で知らせる

### 確かめる

```bash
cd 1-workspace
python check.py CA01-COST-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CA01-COST-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    請求の明細は、**家族で使うクレジットカードの明細**です。

    - 1行ずつ「どの店で、いくら」が書いてある。でも、だれが使ったかは書いていない
    - 買い物のたびに「だれが使ったか」のメモ（タグ）を付ければ、人ごとに合計できる
    - 家賃や電気代のような共通の費用は、決めた割合で分ける

    **例えが合わないところ：** カードの明細は月に1回ですが、クラウドの明細は1時間ごとの行まで書き出せます。

```mermaid
flowchart LR
  R["リソース<br>タグ team・env・owner"] --> CUR["明細（CUR 2.0）<br>S3 に書き出し"]
  CUR --> PY["cost_report.py"]
  CUR --> ATH["Athena の SQL"]
  PY --> RPT["チームごと<br>共通の費用を配る"]
  ATH --> RPT
```

## 仕組みを知ろう

### 1. 明細の1行

| 列 | 意味 | 例 |
|---|---|---|
| `line_item_product_code` | サービス | `AmazonEC2` |
| `line_item_resource_id` | リソース | `i-0c3ml00dev000001` |
| `line_item_usage_type` | 何に使ったか | `BoxUsage:g5.xlarge` |
| `line_item_unblended_cost` | 費用（ドル） | `734.38` |
| `resource_tags` | タグ（キーの頭に`user_`が付く） | `{"user_team": "ml"}` |

実物の明細（AWS Data ExportsのCUR 2.0）は、もっと多くの列を持ちます。このレッスンのデータは、その一部に似せた練習のものです。

### 2. コスト配分タグ

リソースにタグを付けただけでは、Cost Explorerでタグごとに分けられません。請求の管理画面で「コスト配分タグ」として有効にします。画面に出るまで、最大24時間かかります。

過去の月に広げるには、バックフィルを使います（今月と、その前の12か月まで）。ただし、タグを付ける前の費用は、タグなしのままです。

このコースのアカウントで、`project`タグで分けてみました（Cost ExplorerのAPI）。

```text
group key: ['project$']
```

`project$`は「`project`タグの値が空」という意味です。コスト配分タグとして有効にしていないので、全部がここに入りました。

!!! warning "Cost ExplorerのAPIは有料"

    Cost ExplorerのAPIは、1回の呼び出しで$0.01かかります。画面で見るのは無料です。何度も呼ぶプログラムを作るときは、気をつけます。

### 3. 決めるタグと、付け忘れを防ぐ仕組み

| 仕組み | いつ効くか | 強さ |
|---|---|---|
| Terraformの`default_tags` | 作るとき | 書き忘れがない |
| `terraform plan`のレビュー（12章） | 作る前 | 人やプログラムが止める |
| タグのないリソースを週に1回知らせる | 作ったあと | 気づける |
| AWS Organizationsのタグポリシー | いつも | 組織を作ったら使える |

表記ゆれ（`Team`・`team`・`チーム`）は、決まりを決める前に作られたものです。集計のときは読み替え、リソースのタグは直していきます。

### 4. 共通の費用を配る

NATゲートウェイ・監視・サポートのように、どのチームのものとも言えない費用があります。決め方はいくつかあります。

| 配り方 | よいところ | 気をつけること |
|---|---|---|
| チームの直接の費用の割合で配る | 簡単。説明しやすい | 実際の使い方とずれることがある |
| 使った量（通信量など）で配る | 正確 | 量を測る仕組みが要る |
| 等分する | いちばん簡単 | 小さいチームに重い |

ぽけっとラボは、直接の費用の割合で配ります。タグのない費用も、いったん同じように配ります。タグのない費用が減るほど、正確になります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆タグ | リソースに付ける「キー＝値」の印 |
| ☆コスト配分タグ | 請求の集計に使うと有効にしたタグ |
| ☆CUR（コストと使用状況のレポート） | 請求の明細を、1行ずつファイルに書き出したもの。いまはAWS Data Exportsで作る |
| ☆配賦 | 共通の費用を、決めた割合で分けること |
| ☆ショーバック | チームごとの費用を、請求はせずに見せること |

## 自分で書いてみよう　`CA01-COST-001-H1`

**作るファイル：** `aws/15-cost/01-billing/tagging.yml`

<!-- design:aws/15-cost/01-billing/tagging.yml -->
**`tagging.yml`の設計**

1. `required_tags`：`team`・`env`・`owner`。それぞれ`key`（小文字の英字）、`values`か`pattern`、`why`。
    - `team`の値：`app`・`ml`・`data`・`shared`
2. `aliases`：明細にある表記ゆれ（`Team`・`チーム`）を、決めたキーに読み替える。
3. `enforcement`：付け忘れを防ぐ仕組みを3つ以上（`how`と`when`）。`default_tags`を入れる。
4. `cost_allocation`：有効にするタグ、`shared_rule: proportional`、`untagged_target_percent`（5以下）。
5. `export`（明細の書き出しとSQL）、`budgets`（`total`は10月の8割以下。`forecast: true`）、`findings_2027_10`（分かったこと）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-COST-001-H1
```

## 明細を集計するプログラム　`CA01-COST-001-H2`

**作るファイル：** `aws/15-cost/01-billing/cost_report.py`

<!-- design:aws/15-cost/01-billing/cost_report.py -->
**`cost_report.py`の設計**

1. `load(path)`：CSVを読み、`service`・`resource`・`usage`・`cost`（数値）・`tags`（キーの`user_`を外した辞書）のリストにする。
2. `normalize(tags, aliases)`：表記ゆれのキーを読み替える。
3. `by_tag(rows, key)`：タグの値ごとの合計（小数2桁）。タグがなければ`(タグなし)`。
4. `missing_tags(rows, required)`：`team`・`env`・`owner`がそろっていないリソースを、重ならないように並べる。名前のない行は入れない。
5. `allocate(totals)`：`shared`と`(タグなし)`を、ほかの値の合計の割合で配る（小数2桁）。
6. `main`：合計・値ごとの合計・タグなしの割合・配ったあと・そろっていないリソースを出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-COST-001-H2
cd aws/15-cost/01-billing
python cost_report.py ../data/cur_2027-10.csv
```

```text
合計 2,272.66 ドル（約340,899円）
  ml             1,064.38
  app              616.08
  (タグなし)           288.44
  shared           231.26
  data              72.50
タグなし：12.7%
配ったあと： {"app": 798.73, "ml": 1379.94, "data": 93.99}
```

いちばん大きいのは、機械学習の開発のGPU（`g5.xlarge`が2台で約918ドル）でした。1台は`owner`も`env`もありません。`--key env`にすると、開発（約1,003ドル）が本番（約798ドル）より多いことが分かりました。

## 使って確かめよう：AthenaのSQLで集計する

明細が大きくなると、手元のPythonでは読み切れません。S3に置いた明細を、AthenaのSQLで集計します。ここでは、練習のデータで同じ結果になるかを確かめます。

```bash
SUF=$(python -c "import secrets;print(secrets.token_hex(3))")
B=uitho-pocket-billing-$SUF
aws s3api create-bucket --bucket $B --region ap-northeast-1 \
  --create-bucket-configuration LocationConstraint=ap-northeast-1
aws s3api put-bucket-tagging --bucket $B --tagging 'TagSet=[{Key=project,Value=uitho-cloud}]'
aws s3 cp ../data/cur_2027-10.csv s3://$B/cur/billing_period=2027-10/cur.csv
# 自分のワークグループを作る（既定の primary は使わない）。1回の読み取りを100MBまでにする
aws athena create-work-group --name uitho-pocket --tags Key=project,Value=uitho-cloud \
  --configuration "ResultConfiguration={OutputLocation=s3://$B/results/},EnforceWorkGroupConfiguration=true,BytesScannedCutoffPerQuery=104857600"
```

Athenaの画面（ワークグループ`uitho-pocket`）で、データベースと表を作り、集計します。

```sql
CREATE DATABASE IF NOT EXISTS uitho_pocket;

CREATE EXTERNAL TABLE IF NOT EXISTS uitho_pocket.cur (
  bill_billing_period_start_date string, line_item_product_code string,
  line_item_resource_id string, line_item_usage_type string,
  line_item_unblended_cost string, resource_tags string)
PARTITIONED BY (billing_period string)
ROW FORMAT SERDE 'org.apache.hadoop.hive.serde2.OpenCSVSerde'
LOCATION 's3://uitho-pocket-billing-xxxxxx/cur/'
TBLPROPERTIES ('skip.header.line.count'='1');

MSCK REPAIR TABLE uitho_pocket.cur;

SELECT COALESCE(json_extract_scalar(resource_tags, '$.user_team'),
                json_extract_scalar(resource_tags, '$.user_Team'),
                json_extract_scalar(resource_tags, '$["user_チーム"]'),
                '(タグなし)') AS team,
       ROUND(SUM(CAST(line_item_unblended_cost AS double)), 2) AS usd
FROM uitho_pocket.cur WHERE billing_period = '2027-10'
GROUP BY 1 ORDER BY 2 DESC;
```

| team | usd |
|---|---|
| ml | 1064.38 |
| app | 616.08 |
| (タグなし) | 288.44 |
| shared | 231.26 |
| data | 72.5 |

Pythonと同じ結果になりました。読んだのは3,198バイトでした。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Cost Explorerでタグごとに分けられない | コスト配分タグとして有効にしたか。過去の月はバックフィルが要る |
| `(タグなし)`が多すぎる | 表記ゆれを`aliases`で読み替えたか |
| 配ったあとの合計が合わない | `shared`と`(タグなし)`の両方を配ったか |
| Athenaの結果が0行 | `MSCK REPAIR TABLE`でパーティションを読み込んだか |

!!! question "考えてみよう　`CA01-COST-001-Q1`"

    機械学習の木村さんが「GPUは学習のときしか使わないのに、共通の費用まで割合で配られるのはおかしい」と言いました。

    - 木村さんの言うことは、どこが正しく、どこが違いますか。
    - 配り方を変えるなら、どう変えますか。

!!! question "考えてみよう　`CA01-COST-001-Q2`"

    タグのない費用を5%以下にするために、来週から何をしますか。いまあるリソースと、これから作るリソースに分けて考えてください。

## Claudeと答え合わせしよう

```text
CA01-COST-001-H1
tagging.yml を見て、役員会に見せる月のレポートの形を、一緒に考えてください。
```

!!! essential "ここが大事"

    - まず明細を、チーム・環境ごとに分けて読む。分けられない費用の割合が、最初の問題
    - タグは決めるだけでなく、付け忘れを防ぐ仕組みと一緒に使う
    - コスト配分タグは、有効にしないと集計に使えない。タグを付ける前の費用は、あとから分けられない
    - 共通の費用は、決めた割合で配る。配り方は説明できるものにする

## 片付け

```bash
aws athena delete-work-group --work-group uitho-pocket --recursive-delete-option
aws s3 rb s3://$B --force
```

Athenaで作った表とデータベースは、先に`DROP TABLE`・`DROP DATABASE`で消しておきます。

!!! next "次のレッスン"

    次は、明細で見つけた無駄を減らします。使っていないディスクやIPアドレスをプログラムで見つけ、S3のライフサイクルで保存の費用を下げます。
