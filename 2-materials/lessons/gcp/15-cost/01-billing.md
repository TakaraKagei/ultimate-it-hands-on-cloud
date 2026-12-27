---
id: CG01-COST-001
title: 請求を読み、ラベルを設計する：チームごとの費用と、共通の費用の配り方
level: クラウド
area: 費用の最適化
required: true
time_min: 180
cost: 0円（BigQuery で数KBを読む。無料枠の中）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Export Cloud Billing data to BigQuery"
    url: "https://cloud.google.com/billing/docs/how-to/export-data-bigquery"
  - title: "Structure of Detailed data export"
    url: "https://cloud.google.com/billing/docs/how-to/export-data-bigquery-tables/detailed-usage"
  - title: "Creating and managing labels"
    url: "https://cloud.google.com/resource-manager/docs/creating-managing-labels"
  - title: "BigQuery pricing"
    url: "https://cloud.google.com/bigquery/pricing"
---

# 請求を読み、ラベルを設計する：チームごとの費用と、共通の費用の配り方

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 請求の明細から、何にいくらかかっているかを読み取れる
- チーム・環境・担当者のラベルを決め、付け忘れを防ぐ仕組みを選べる
- 共通の費用とラベルのない費用を、使った割合で配れる
- 明細を、PythonとBigQueryのSQLの両方で集計し、結果を比べられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/15-cost/01-billing/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/15-cost/data/billing_2027-10.csv` | 最初からある（10月の明細。BigQueryへの書き出しに似せた練習のデータ） |
| `gcp/15-cost/data/billing_2027-10.ndjson`・`billing_schema.json` | 最初からある（同じ明細を、BigQueryに読み込む形にしたもの） |
| `gcp/15-cost/01-billing/tagging.yml` | 自分で作る（`CG01-COST-001-H1`） |
| `gcp/15-cost/01-billing/cost_report.py` | 自分で作る（`CG01-COST-001-H2`） |
| `gcp/15-cost/01-billing/architecture.drawio` | 自分で描く（`CG01-COST-001-D1`） |

## 案件の場面

!!! case "なぜ31万円になったのか、だれも説明できません"

    **CTO 田中さん：** 先月まで18万円くらいだったのに、10月は31万円でした。投資家にも、チームごとの費用を聞かれて答えられなくて。
    **データ担当 伊藤さん：** 請求のレポートは見ているんですが、サービスごとの合計しか分からないんです。
    **先輩 真壁さん：** まず明細を、チームごとに分けて読もう。分けられないものが多いなら、それが最初の問題だ。

`hearing.md`を読んでから進みます。

## まず想像で構成図を描こう　`CG01-COST-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/15-cost/01-billing/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/15-cost/01-billing/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - リソースに付けたタグ（ラベル）を手がかりに、請求の明細を書き出すまで
    - 書き出した明細を SQL とスクリプトで集計し、チームごとのレポートにするまで
    - 予算を超えそうなときに、チームのリーダーに知らせる仕組み

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. すべての**リソース**に、ラベル（team・env・owner）を付ける。**Terraform**のdefault_labelsで、作るときに付ける
    2. **Cloud Billingの書き出し**で、詳細な使用料金を**BigQuery**に書き出す
    3. BigQueryのSQLと**cost_report.py**で、明細をチームごとに集計する。共通の費用とラベルのない費用は、チームの直接の費用の割合で配る
    4. **チームごとのレポート**を、**チームのリーダー**に渡す。ラベルのない費用は5%以下を目標にする
    5. Cloud Billingの**予算**で、全体（月27万円）と機械学習の開発（月8万円）を決め、50%・80%・100%で知らせる

### 確かめる

```bash
cd 1-workspace
python check.py CG01-COST-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-COST-001-D1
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
    - 買い物のたびに「だれが使ったか」のメモ（ラベル）を付ければ、人ごとに合計できる
    - 家賃や電気代のような共通の費用は、決めた割合で分ける

    **例えが合わないところ：** カードの明細は月に1回ですが、クラウドの明細は1時間ごとの行まで書き出せます。

```mermaid
flowchart LR
  R["リソース<br>ラベル team・env・owner"] --> BQ["明細<br>BigQuery に書き出し"]
  BQ --> PY["cost_report.py"]
  BQ --> SQL["BigQuery の SQL"]
  PY --> RPT["チームごと<br>共通の費用を配る"]
  SQL --> RPT
```

## 仕組みを知ろう

### 1. 明細の1行

Cloud Billingは、明細をBigQueryに書き出せます（請求先アカウントの設定で有効にした日から）。このレッスンでは、その一部に似せた練習のデータを使います。

| 列 | 意味 | 例 |
|---|---|---|
| `service.description` | サービス | `Compute Engine` |
| `sku.description` | 何に使ったか | `Nvidia L4 GPU running in Tokyo` |
| `resource.name` | リソース（詳細な使用料金の書き出しにだけある） | `ml-train-1` |
| `cost` | 割引の前の費用 | `734.38` |
| `credits` | 割引（負の値のリスト） | `[{"name": "Committed use discount", "amount": -146.88}]` |
| `labels` | ラベル（キーと値のリスト） | `[{"key": "team", "value": "ml"}]` |

本当に払う額は、`cost`に`credits`を足したものです。公式のSQLの例も、`cost`に`credits`の`amount`を足して計算しています。`cost`だけを足すと、割引の分だけ多く見えます。

### 2. ラベルは、使ったときのものが入る

明細の`labels`は、使ったときのリソースのラベルです。公式の説明でも、ラベルの費用は、ラベルを付けた日からの分だけが出ます。だから、ラベルの決まりは早く決めるほど得です。

BigQueryのデータセットで、`Team`と`チーム`のラベルを試しました。どちらも断られました。

```text
Label key "チーム" has invalid characters.
Label key "Team" has invalid characters.
```

Google Cloudでは、こうした表記ゆれは起きにくくなっています。練習のデータの`チーム`は、ほかの道具（請求のCSVを手で直したものなど）から来た例です。`teamname`のような、決まりと違う名前の表記ゆれは起こります。

### 3. 決めるラベルと、付け忘れを防ぐ仕組み

| 仕組み | いつ効くか | 強さ |
|---|---|---|
| Terraformの`default_labels` | 作るとき | 書き忘れがない |
| `terraform plan`のレビュー（12章） | 作る前 | 人やプログラムが止める |
| ラベルのないリソースを週に1回知らせる | 作ったあと | 気づける |
| 組織のタグと組織のポリシー | いつも | 組織を作ったら使える |

### 4. 共通の費用を配る

Cloud NAT・監視・サポートのように、どのチームのものとも言えない費用があります。

| 配り方 | よいところ | 気をつけること |
|---|---|---|
| チームの直接の費用の割合で配る | 簡単。説明しやすい | 実際の使い方とずれることがある |
| 使った量（通信量など）で配る | 正確 | 量を測る仕組みが要る |
| 等分する | いちばん簡単 | 小さいチームに重い |

ぽけっとラボは、直接の費用の割合で配ります。ラベルのない費用も、いったん同じように配ります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆ラベル | リソースに付ける「キー＝値」の印 |
| ☆請求データの書き出し | 請求の明細を、BigQueryの表に毎日書き出す機能 |
| ☆クレジット | 割引や無料枠の分。明細では負の値になる |
| ☆配賦 | 共通の費用を、決めた割合で分けること |
| ☆ショーバック | チームごとの費用を、請求はせずに見せること |

## 自分で書いてみよう　`CG01-COST-001-H1`

**作るファイル：** `gcp/15-cost/01-billing/tagging.yml`

<!-- design:gcp/15-cost/01-billing/tagging.yml -->
**`tagging.yml`の設計**

1. `required_tags`：`team`・`env`・`owner`。それぞれ`key`（小文字の英字）、`values`か`pattern`、`why`。
    - `team`の値：`app`・`ml`・`data`・`shared`
2. `aliases`：明細にある表記ゆれ（`teamname`・`チーム`）を、決めたキーに読み替える。
3. `enforcement`：付け忘れを防ぐ仕組みを3つ以上（`how`と`when`）。`default_labels`を入れる。
4. `cost_allocation`：`shared_rule: proportional`、`untagged_target_percent`（5以下）。
5. `export`（BigQueryへの書き出しとSQL）、`budgets`（`total`は10月の8割以下。`forecast: true`）、`findings_2027_10`（分かったこと）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-COST-001-H1
```

## 明細を集計するプログラム　`CG01-COST-001-H2`

**作るファイル：** `gcp/15-cost/01-billing/cost_report.py`

<!-- design:gcp/15-cost/01-billing/cost_report.py -->
**`cost_report.py`の設計**

1. `load(path)`：CSVを読み、`service`・`resource`・`sku`・`cost`・`labels`のリストにする。
    - `cost`は、`cost`に`credits`を足した数値（小数2桁）
    - `labels`は、キーと値のリストを辞書にしたもの
2. `normalize(labels, aliases)`：表記ゆれのキーを読み替える。
3. `by_label(rows, key)`：ラベルの値ごとの合計（小数2桁）。ラベルがなければ`(ラベルなし)`。
4. `missing_labels(rows, required)`：`team`・`env`・`owner`がそろっていないリソースを、重ならないように並べる。名前のない行は入れない。
5. `allocate(totals)`：`shared`と`(ラベルなし)`を、ほかの値の合計の割合で配る（小数2桁）。
6. `main`：合計・値ごとの合計・ラベルなしの割合・配ったあと・そろっていないリソースを出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-COST-001-H2
cd gcp/15-cost/01-billing
python cost_report.py ../data/billing_2027-10.csv
```

```text
合計 2,089.06 ドル（約313,359円）
  ml               880.78
  app              616.08
  (ラベルなし)          288.44
  shared           231.26
  data              72.50
ラベルなし：13.8%
配ったあと： {"app": 820.1, "ml": 1172.45, "data": 96.51}
```

いちばん大きいのは、機械学習の開発のGPU（L4が2台）でした。割引を引いても約734ドルです。1台は`owner`も`env`もありません。

## 使って確かめよう：BigQueryのSQLで集計する

本物の請求データは、BigQueryに書き出されます。ここでは、同じ形の表に練習のデータを読み込み、SQLで集計します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/15-cost/data
# 1日で表が消えるデータセットを作る
bq --location=asia-northeast1 mk --dataset --label project:uitho-cloud \
  --default_table_expiration 86400 uitho_pocket
bq load --source_format=NEWLINE_DELIMITED_JSON \
  uitho_pocket.billing billing_2027-10.ndjson billing_schema.json
```

```sql
SELECT COALESCE(
         (SELECT value FROM UNNEST(labels) WHERE key IN ('team', 'teamname', 'チーム') LIMIT 1),
         '(ラベルなし)') AS team,
       ROUND(SUM(cost + IFNULL((SELECT SUM(c.amount) FROM UNNEST(credits) c), 0)), 2) AS usd
FROM uitho_pocket.billing
WHERE invoice.month = '202710'
GROUP BY team ORDER BY usd DESC;
```

| team | usd |
|---|---|
| ml | 880.78 |
| app | 616.08 |
| (ラベルなし) | 288.44 |
| shared | 231.26 |
| data | 72.5 |

Pythonと同じ結果になりました。`labels`と`credits`は、行の中のリストです。`UNNEST`で開いてから、取り出したり足したりします。

## よくあるつまずき

| 状況| 確認すること |
|---|---|
| 合計が請求書より多い | `credits`を足したか |
| リソースごとに分けられない | 詳細な使用料金の書き出しを有効にしたか（標準の書き出しには、リソースの名前がない） |
| 過去の月が分けられない | ラベルの費用は、付けた日からの分だけ出る |
| `UNNEST`のところでエラー | `labels`は行の中のリスト。`(SELECT … FROM UNNEST(labels))`の形で書く |

!!! question "考えてみよう　`CG01-COST-001-Q1`"

    機械学習の木村さんが「GPUは学習のときしか使わないのに、共通の費用まで割合で配られるのはおかしい」と言いました。

    - 木村さんの言うことは、どこが正しく、どこが違いますか。
    - 配り方を変えるなら、どう変えますか。

!!! question "考えてみよう　`CG01-COST-001-Q2`"

    ラベルのない費用を5%以下にするために、来週から何をしますか。いまあるリソースと、これから作るリソースに分けて考えてください。

## Claudeと答え合わせしよう

```text
CG01-COST-001-H1
tagging.yml を見て、役員会に見せる月のレポートの形を、一緒に考えてください。
```

!!! essential "ここが大事"

    - まず明細を、チーム・環境ごとに分けて読む。分けられない費用の割合が、最初の問題
    - ラベルは決めるだけでなく、付け忘れを防ぐ仕組みと一緒に使う
    - ラベルの費用は、付けた日からの分だけ出る。早く決めるほど、分けられる月が増える
    - 本当に払う額は、`cost`に`credits`を足したもの

## 片付け

```bash
bq rm -r -f -d uitho_pocket
```

!!! next "次のレッスン"

    次は、明細で見つけた無駄を減らします。使っていないディスクやIPアドレスをプログラムで見つけ、Cloud Storageのライフサイクルで保存の費用を下げます。
