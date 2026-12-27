---
id: CG01-ML-002
title: BigQuery MLで予測する：SQLで時系列のモデルを作り、ベースラインと比べる
level: クラウド
area: 機械学習
required: true
time_min: 150
cost: 1円未満（モデルを作るのは最低料金の10MB分、約$0.003。クエリは毎月1TiBまで無料）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "The CREATE MODEL statement for ARIMA_PLUS models"
    url: "https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-time-series"
  - title: "The CREATE MODEL statement for ARIMA_PLUS_XREG models"
    url: "https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-multivariate-time-series"
  - title: "The ML.FORECAST function"
    url: "https://cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-forecast"
  - title: "BigQuery pricing（BigQuery ML）"
    url: "https://cloud.google.com/bigquery/pricing#bigquery-ml-pricing"
---

# BigQuery MLで予測する：SQLで時系列のモデルを作り、ベースラインと比べる

## このページでできるようになること

- BigQuery MLで、店・商品ごとの時系列のモデルを、1つのSQLでまとめて作れる
- 予測と、ベースラインを、同じ行・同じ期間で比べられる
- 「何日先か」で結果が変わることを、数字で説明できる
- 外から与える値（気温・雨）を使うモデルと、その漏れの扱いを判断できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/08-ml/data/sales_daily.csv` | 最初からある（2年分の売上） |
| `gcp/08-ml/02-bqml/sql/` | 自分で作る（`CG01-ML-002-H1`）：5つのSQL |
| `gcp/08-ml/02-bqml/results.yml` | 自分で作る（`CG01-ML-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満。モデルを作るのは$312.5／TiBだが、最低料金の10MB分（約$0.003）で済んだ。予測と評価のクエリは、毎月1TiBの無料枠に入る |
| かかる時間 | SQLを書いて動かすのに約1時間半。モデルの学習は1つ5〜9秒 |
| 必要な権限 | 練習用プロジェクトの編集者 |
| 作るもの | BigQueryのデータセット`uitho_komorebi`（表1つ・ビュー2つ・モデル2つ）。確かめたら消す |

!!! mydiagram "今回作るアーキテクチャ"

    08章の最初のレッスンで描いた自分の構成図（`gcp/08-ml/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の左上の「BigQuery ML」です。SQL だけでモデルを作り、ベースラインと比べます
    - 図の BigQuery ML に、どの値と比べて勝ったら採用するかを書きこもう

## 案件の場面

!!! case "まず、いちばん手軽なやり方で"

    **先輩 真壁さん：** いきなり学習の仕組みを組む前に、BigQuery MLで試そう。データをBigQueryに入れれば、SQLだけで時系列のモデルが作れる。これでベースラインに勝てるなら、それが一番安くて簡単だ。
    **あなた：** 比べるときは、01で測ったベースラインと、同じ日・同じ行で比べます。

## まずイメージをつかもう

!!! analogy "例えると"

    ARIMA_PLUSは、**過去の売上の「くせ」を覚える店長**です。

    - 曜日のくせ（週末は多い）、季節のくせ（冬は温かいのが出る）、祝日のくせを覚える
    - 覚えたくせで、この先の数を書き出す。ただし、書き出したあとの実際の数は見ない
    - ARIMA_PLUS_XREGは、さらに「明日は暑い」という天気予報も聞いてから書き出す店長

    **例えが合わないところ：** 本物の店長は、毎日の結果を見て書き直します。モデルは、学習した日から先を一度に書き出すので、先の日ほど古い情報で予測することになります。

```mermaid
flowchart LR
  C["sales_daily.csv"] --> T["表 sales"]
  T --> O["ビュー sales_open<br>休みの日を除く"]
  O --> TR["ビュー train<br>12月3日まで"]
  TR --> M1["ARIMA_PLUS<br>売上だけ"]
  TR --> M2["ARIMA_PLUS_XREG<br>気温・雨・祝日も"]
  M1 --> F["ML.FORECAST<br>28日分"]
  M2 --> F
  O --> E["12月4日〜31日の<br>実際の数・ベースライン"]
  F --> W["WAPEを比べる"]
  E --> W
```

## 仕組みを知ろう

### 1. 1つの文で15本の時系列

`time_series_id_col = ['store_id', 'item']`と書くと、店と商品の組み合わせ（5店×3商品＝15本）ごとに、別々のモデルをまとめて作ります。`holiday_region = 'JP'`で、日本の祝日の効き方も学びます。

### 2. 予測は「学習した日」から先

`ML.FORECAST`は、学習に使った最後の日（12月3日）の翌日から、`horizon`の日数だけ予測します。28日目の予測は、28日前の情報で作られています。一方、ベースライン（先週の同じ曜日）は、いつも7日前の実際の数を使います。

### 3. 外から与える値

ARIMA_PLUS_XREGは、予測したい日の気温・雨を、`ML.FORECAST`の3つめの引数で受け取ります。評価では実際の天気を渡せますが、本番で分かるのは天気予報だけです（01で考えた漏れ）。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>BigQuery ML | BigQueryの中で、SQLでモデルを作り、予測できる機能 |
| ☆ARIMA_PLUS | BigQuery MLの時系列のモデル。曜日・季節・祝日のくせを自動で扱う |
| ☆予測の長さ（Horizon） | 何日先まで予測するか。先ほど外れやすい |

!!! question "考えてみよう　`CG01-ML-002-Q1`"

    ARIMA_PLUSで28日先まで予測し、28日分のWAPEをベースラインと比べたら、モデルのほうが悪くなりました（21.1%と19.8%）。

    - 「BigQuery MLは使えない」と結論してよいですか。比べ方の何が公平でないか、説明してください。
    - 毎朝の発注に使うなら、どう比べるのが公平ですか。

## 自分で書いてみよう　`CG01-ML-002-H1`

**作るファイル：** `gcp/08-ml/02-bqml/sql/`の5つ

<!-- design:gcp/08-ml/02-bqml/sql/ -->
**SQLの設計**

1. `01_views.sql`：ビューを2つ作る。
    - `sales_open`：その店の全商品が0の日を除く（`GROUP BY date, store_id`と`HAVING SUM(qty) > 0`）
    - `train`：`sales_open`のうち、`2025-12-03`まで
2. `02_arima.sql`：`ARIMA_PLUS`のモデル`arima`を作る。
    - `time_series_id_col`は店と商品、`horizon`は28、`holiday_region`は`JP`
    - 学習は`train`から
3. `03_eval.sql`：28日分の予測と、`sales_open`の12月4日〜31日の実際の数・7日前の数（ベースライン）をつなぐ。
    - 「1〜7日先」（12月10日まで）と「8〜28日先」に分ける
    - 商品ごとのWAPEを、`GROUP BY ROLLUP`で出す
4. `04_xreg.sql`：`ARIMA_PLUS_XREG`のモデル`arima_xreg`を作る。`temp_max`・`rain_mm`・`is_holiday`も入れる。
5. `05_eval_xreg.sql`：`ML.FORECAST`の3つめの引数で、予測したい日の気温・雨・祝日を渡し、同じようにWAPEを出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-ML-002-H1
```

## 試してみよう

データセットを作り、CSVを読み込みます。プロジェクトIDは、自分のものに置き換えます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/08-ml
P=自分のプロジェクトID
bq --location=asia-northeast1 mk --dataset --label=project:uitho-cloud "${P}:uitho_komorebi"
bq --location=asia-northeast1 load --source_format=CSV --skip_leading_rows=1 uitho_komorebi.sales data/sales_daily.csv \
  date:DATE,store_id:STRING,item:STRING,qty:INT64,temp_max:FLOAT64,rain_mm:FLOAT64,is_holiday:INT64
cd 02-bqml
for f in sql/01_views.sql sql/02_arima.sql sql/03_eval.sql; do
  bq --location=asia-northeast1 query --use_legacy_sql=false --format=pretty < $f
done
```

!!! warning "zshでは`$P:u`が別の意味になる"

    最初は`$P:uitho_komorebi`と書いて、「名前が正しくない」と言われました。zshでは`$P:u`が「大文字にする」という意味になります。`"${P}:uitho_komorebi"`のように、波かっこで囲みます。

### 確かめる

実際の結果です（WAPE、%）。ベースラインと同じ行（休みの日と、7日前が休みの日を除いた420行）で比べています。

| 期間 | ベースライン | ARIMA_PLUS | ARIMA_PLUS_XREG |
|---|---|---|---|
| 1〜7日先（105行） | 20.9 | 17.5 | **15.7** |
| 8〜28日先（315行） | 19.4 | 22.3 | 21.6 |
| 28日すべて | 19.8 | 21.1 | 20.1 |

- 28日すべてで比べると、どちらのモデルもベースラインに負けました
- 1〜7日先だけなら、どちらも勝ちました。気温を使うモデルは、01で決めた「15%以上よくする」も満たします
- 冷たいコーヒーは、どのやり方でも60〜85%外れました

気温の予報が外れた場合も試しました。日によって-3〜+3℃ずらした気温を渡すと、1〜7日先は15.7%から16.7%になりました。悪くなりますが、ベースライン（20.9%）よりは良いままです（`sql/06_eval_xreg_noisy.sql`）。

学習は、ARIMA_PLUSが約5秒、ARIMA_PLUS_XREGが約9秒でした。どちらも、料金は最低料金の10MB分でした。

## 自分で書いてみよう　`CG01-ML-002-H2`

**作るファイル：** `gcp/08-ml/02-bqml/results.yml`

<!-- design:gcp/08-ml/02-bqml/results.yml -->
**`results.yml`の設計**

1. `baseline`・`arima_plus`・`arima_plus_xreg`：それぞれ`days_1_7`と`days_8_28`のWAPE。
2. `findings`：結果から分かったこと（2つ以上）。どこで勝ち、どこで負けたか、なぜか。
3. `decision`：`use_model`・`horizon_days`・`retrain`（学び直す頻度）・`production_weather`（本番で渡す天気）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-ML-002-H2
```

!!! question "考えてみよう　`CG01-ML-002-Q2`"

    S03は、2025年10月から近くの競合店で客が減っています（01のヒアリング）。

    - ARIMA_PLUSは、2年分のデータで学習しています。S03の予測は、多めと少なめのどちらに外れやすいと思いますか。
    - 毎朝学び直すと、この外れはどうなりますか。学び直しだけで足りないときは、何をしますか。

## Claudeと答え合わせしよう

```text
CG01-ML-002-H2
results.yml を見て、この判断で木下さん（代表）に「AIを使いましょう」と提案してよいか、足りない確認を一緒に考えてください。
```

!!! essential "ここが大事"

    - まず一番手軽なやり方（BigQuery ML）で、ベースラインに勝てるかを試す
    - 比べるときは、同じ行・同じ期間で。何日先の予測かで、結果は大きく変わる
    - 勝てる範囲（7日先まで）だけで使う。外から与える値は、本番で分かる値で確かめる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Not found: Dataset ... in location US` | `--location=asia-northeast1`を付けたか |
| 名前が正しくないと言われる | zshで`$P:u`と書いていないか。`"${P}:..."`にする |
| `ML.FORECAST`でXREGの予測がエラー | 3つめの引数に、予測したい日の`date`・店・商品・説明の値を全部渡したか |
| ベースラインと行の数が合わない | 休みの日と、7日前が休みの日を、両方で除いたか |

## 片付け

```bash
bq rm -r -f -d "${P}:uitho_komorebi"
bq ls
```

データセットを消すと、中の表・ビュー・モデルも一緒に消えます。

!!! next "次のレッスン"

    次は、Vertex AIで、自分で書いた学習のコードを動かします。BigQuery MLでは扱えない特徴量（7日前の数や、4週間の平均）も使い、Model Registryに登録して、バッチ予測で7日分を出します。
