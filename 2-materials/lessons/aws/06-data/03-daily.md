---
id: CA01-DATA-003
title: 毎朝の集計を自動化する：品質チェックと、やり直せる集計
level: クラウド
area: データ分析基盤
required: true
time_min: 240
cost: 1円未満（EventBridge Schedulerは月1,400万回まで無料）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Amazon EventBridge pricing（Scheduler）"
    url: "https://aws.amazon.com/eventbridge/pricing/"
  - title: "Using Amazon EventBridge Scheduler with Lambda"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/with-eventbridge-scheduler.html"
  - title: "Update Iceberg table data（Athena）"
    url: "https://docs.aws.amazon.com/athena/latest/ug/querying-iceberg-updating-iceberg-table-data.html"
---

# 毎朝の集計を自動化する：品質チェックと、やり直せる集計

## このページでできるようになること

- 届いたデータを、集計の前に確かめる処理を書ける（届いていない店、POSと合わない数字、重複）
- 何回動いても同じ結果になる集計（その日を消してから入れる）を、AthenaのIcebergの表で作れる
- LambdaとEventBridge Schedulerで、毎朝6時に動かせる
- やり直すべき失敗と、人が確かめるべき失敗を分け、失敗に気づく仕組みを付けられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/06-data/03-daily/job/checks.py`・`engines.py`・`main.py` | 自分で作る（`CA01-DATA-003-H1`） |
| `aws/06-data/03-daily/sql/athena_daily_summary.sql` | 自分で作る（日別の集計の表） |
| `aws/06-data/03-daily/infra/` | 自分で作る（`CA01-DATA-003-H2`） |

02のレッスン（Athena）のデータが、残っている前提です。片付けてしまったときは、もう一度作ってから始めます。

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満。EventBridge Schedulerは月1,400万回まで無料。1回の集計で読むのは数MB |
| かかる時間 | `terraform apply`は1分ほど |
| 作るもの | Lambda、EventBridge Scheduler、アラーム、SNSのトピック |

!!! mydiagram "今回作るアーキテクチャ"

    06章の最初のレッスンで描いた自分の構成図（`aws/06-data/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中の**EventBridge Scheduler・Lambda・SNS**（毎朝の集計）です
    - 品質の確かめで止まったとき、図のどこまでデータが進むかを書きこもう

## 案件の場面

!!! case "2店が届いていなかった"

    **お客さま 竹内さん：** 先月、2店のCSVが届いていなかったのに気づかず、少ない売上のまま役員会に出してしまいました。毎朝自動にしたら、もっと気づかなくなりませんか？
    **先輩 真壁さん：** 自動にするなら、確かめるのも自動にします。POSは、店ごとの件数と合計を別に送っています。それと合わなければ、集計せずに知らせます。少ない数字を出すより、「まだ出せません」のほうがずっといいです。

## まずイメージをつかもう

!!! analogy "例えると"

    毎朝の集計は、**レジ締め**です。

    - 閉店後、レジの中のお金を数え、レシートの合計と合わせる（POSの`control`と照合）
    - 合わなければ、売上として記帳しない。原因を調べてから記帳する
    - 記帳をやり直すときは、その日のページを消してから書き直す（二重に記帳しない）

    **例えが合わないところ：** お店のレジ締めは、合わなくても翌日の営業は始められます。集計は、合わないまま出すと、役員会の判断を誤らせます。だから「出さない」を選びます。

```mermaid
flowchart TD
  T["毎朝6時（日本時間）<br>EventBridge Scheduler"] --> J["ジョブ（前日の分）"]
  J --> C{"確かめる<br>店はそろった？<br>POS と合う？<br>重複は？"}
  C -->|"問題あり"| F["集計しない<br>失敗として終える"]
  F --> A["アラーム → 担当者"]
  C -->|"問題なし"| L["その日を消してから入れる<br>sales・daily_summary"]
```

## 仕組みを知ろう

### 1. 何を確かめるか

| 確かめること | 見つけるもの |
|---|---|
| 店の一覧にある店が、全部届いているか | 先月の「2店が届いていない」 |
| 店ごとの件数と合計が、POSの`control`と合うか | 途中で切れたファイル、書き換え |
| 金額 ＝ 数量 × 単価 − 値引き | 計算の誤り、書き換え |
| `sale_id`が重ならないか | 送り直しで、同じ行が2回入った |
| ファイルの日付と、売上の日付が同じか | 違う日のファイルを置いた |

確かめるのは、届いたままの`raw_sales`です。分析用の表へ入れる前に止めます。

### 2. やり直せる集計（冪等）

集計を2回動かしても、1日分だけになるようにします。方法は「その日を消してから入れる」です。

AthenaのIcebergの表では、`DELETE`してから`INSERT`します。文ごとに確定するので、途中で落ちると、消しただけで止まることがあります。もう一度動かせば直ります。

同じ日を`INSERT`だけで2回入れると、16,345行が32,690行になりました。`DELETE`してから入れると、16,345行のままでした。

### 3. やり直す失敗と、やり直さない失敗

| 失敗 | 例 | どうするか |
|---|---|---|
| データの問題 | 店が届いていない、合計が合わない | やり直さない。失敗として終え、人が確かめる |
| 一時的な失敗 | 呼び出しの混雑 | Schedulerが、呼び出しをやり直す |

データの問題は、何度動かしても同じです。Lambdaは、非同期のやり直しを0回にします。失敗は、LambdaのErrorsのアラームで気づきます。

### 4. 毎朝6時に動かす

| 項目 | 内容 |
|---|---|
| 仕組み | EventBridge Scheduler → Lambda |
| 時刻帯 | `schedule_expression_timezone = "Asia/Tokyo"` |
| 呼び方 | Schedulerのロールが`lambda:InvokeFunction` |

時刻帯を書かないと、UTCの6時（日本時間の15時）に動きます。ジョブは、日付を渡されなければ「日本時間の前日」を集計します。届くのが遅れた日の分は、日付を渡して手で動かします。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>データ品質チェック | データを使う前に、欠け・重複・食い違いがないかを確かめること |
| <span class="term-star">★</span>冪等（べきとう） | 何回動かしても、1回動かしたのと同じ結果になること |
| ☆照合（コントロールトータル） | 別に送られた件数や合計と、届いたデータを突き合わせること |
| ☆EventBridge Scheduler | 決めた時刻や間隔で、Lambdaなどを呼ぶ仕組み。時刻帯を指定できる |

!!! question "考えてみよう　`CA01-DATA-003-Q1`"

    ある朝、S017の店だけCSVが届かず、集計が止まりました。店に確かめると、POSの故障で、届くのは明日の昼だそうです。

    - 39店分だけで、今朝の数字を出すべきですか。だれが、何をもとに決めますか。
    - 出すと決めたとき、仕組みのどこを変えますか。明日S017が届いたら、どうしますか。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`job/`の3つのファイルで、毎朝、前の日の売上を確かめてから集計するLambdaを作ります。

- `checks.py`：お店から届いた件数・金額の控えと、実際のデータを比べて、問題を一覧にする
- `engines.py`の`AthenaEngine`：Athenaにクエリを流して、結果を受け取る。前の日のデータを消してから入れ直す
- `main.py`：問題がなければ集計し、あれば止めてログに出す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | クエリを流して、終わるまで待つ | `AthenaEngine`の、どのクエリでも使う |
| 2 | 結果を、辞書のリストにする | `AthenaEngine`の`read_control`・`stores`・`raw_stats` |

`engines.py`では、PythonからAthenaにクエリを流します。書く前に、呼び出しの流れと、結果の形を、手元で小さく試します。Athenaは、04章と同じく**moto**（AWSのまね）を使います。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. クエリを流して、終わるまで待つ

**目的：** `AthenaEngine`は、クエリを流したら、終わるのを待ってから次へ進みます。Athenaは流した直後に番号だけを返すので、状態を見ながら待つ書き方を試します。

Athenaのクエリは、すぐには終わりません。`start_query_execution`で流すと、クエリの番号（`QueryExecutionId`）だけがすぐに返ります。そのあと、`get_query_execution`で状態を見て、`SUCCEEDED`・`FAILED`・`CANCELLED`のどれかになるまで、少しずつ待ちます。

```python title="一般形"
ath = boto3.client("athena")
ath.create_work_group(Name="名前", Configuration={"ResultConfiguration": {"OutputLocation": "s3://結果を置く場所/"}})
ath.start_query_execution(QueryString="SQL", WorkGroup="名前", QueryExecutionContext={"Database": "データベース名"})["QueryExecutionId"]
ath.get_query_execution(QueryExecutionId=番号)["QueryExecution"]["Status"]["State"]   # 状態を見る
```

```pycon
>>> from moto import mock_aws
>>> mock = mock_aws()
>>> mock.start()
>>> import boto3
>>> ath = boto3.client("athena", region_name="ap-northeast-1")
>>> r = ath.create_work_group(Name="uitho-wg", Configuration={"ResultConfiguration": {"OutputLocation": "s3://uitho-results/"}})
>>> q = ath.start_query_execution(QueryString="SELECT store_id FROM stores", WorkGroup="uitho-wg", QueryExecutionContext={"Database": "bookstore"})["QueryExecutionId"]
>>> st = ath.get_query_execution(QueryExecutionId=q)["QueryExecution"]["Status"]
>>> st["State"]
'SUCCEEDED'
>>> mock.stop()
```

まねのAthenaは、すぐに`SUCCEEDED`になります。本物では、しばらく`QUEUED`・`RUNNING`が続くので、`while`で`time.sleep(1)`しながら待ちます。`FAILED`のときは、`st["StateChangeReason"]`に理由が入ります。

`ExecutionParameters`に値のリストを渡すと、SQLの`?`に順に入ります（値を文字列でSQLにつなげないので、安全です）。

### 2. 結果を、辞書のリストにする

**目的：** `raw_stats`などは、クエリの結果を、お店ごとの辞書のリストにして返します。結果がいくつかに分かれて返るときも、全部を読みます。

結果は`get_query_results`で読みます。結果が多いと、何回かに分けて返ります（**ページ**）。`ath.get_paginator("get_query_results").paginate(QueryExecutionId=q)`を使って、ページを1つずつ`for`で回します。

1ページの形は、次のようになっています。**1行目は列の名前**で、値はどれも文字列（`VarCharValue`）です。この形を、扱いやすい辞書のリストに変えます。

```pycon
>>> page = {"ResultSet": {"Rows": [
...     {"Data": [{"VarCharValue": "store_id"}, {"VarCharValue": "lines"}]},
...     {"Data": [{"VarCharValue": "S01"}, {"VarCharValue": "120"}]},
...     {"Data": [{"VarCharValue": "S02"}, {"VarCharValue": "98"}]},
... ]}}
>>> rows = [[c.get("VarCharValue") for c in r["Data"]] for r in page["ResultSet"]["Rows"]]
>>> rows
[['store_id', 'lines'], ['S01', '120'], ['S02', '98']]
>>> head, *body = rows
>>> head
['store_id', 'lines']
>>> body
[['S01', '120'], ['S02', '98']]
>>> [dict(zip(head, r)) for r in body]
[{'store_id': 'S01', 'lines': '120'}, {'store_id': 'S02', 'lines': '98'}]
```

`head, *body = rows`は、1つ目を`head`へ、残り全部をリストにして`body`へ入れる書き方です。`zip(head, r)`は、列の名前と値を組にします。それを`dict`で辞書にします。数は文字列のままなので、比べる前に`int`で数へ直します。

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CA01-DATA-003-H1`

**作るファイル：** `aws/06-data/03-daily/job/checks.py`・`engines.py`・`main.py`

<!-- design:aws/06-data/03-daily/job/main.py -->
**ジョブの設計**

1. `checks.py`（クラウドのサービスを呼ばない）：
    - `parse_control(text)`：`store_id,lines,amount`のCSVを、数にして返す
    - `compare(stats, control, expected_stores)`：問題の文の一覧を返す。空なら集計してよい
2. `engines.py`（`AthenaEngine`）：
    - `read_control`・`stores`・`raw_stats`・`load_day`を持つ。クエリは`WorkGroup`を指定して流し、終わるまで待つ
    - `raw_stats`：店ごとの`lines`・`amount`・`bad_amount`・`ids`・`bad_date`（1回のクエリで）
    - `load_day`：その日を`DELETE`してから`INSERT`（`sales`と`daily_summary`）
3. `main.py`：
    - `run(day, engine)`：`control`を読めなければ、または問題があれば、ログ（`severity: ERROR`と問題の一覧）を出して`QualityError`
    - 問題がなければ`load_day`を1回呼び、`{"day", "stores", "lines"}`を返す
    - Lambdaの入口`handler(event, context)`（`event`の`date`、なければ日本時間の前日）
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DATA-003-H1
```

## 自分で書いてみよう　`CA01-DATA-003-H2`

**作るファイル：** `aws/06-data/03-daily/infra/`の4つの`.tf`

<!-- design:aws/06-data/03-daily/infra/main.tf -->
**`main.tf`の設計**

1. `job/`の3つのファイルをzipにしたLambda（Python 3.13・arm64・タイムアウト300秒）。環境変数で`DATABASE`・`WORKGROUP`・`BUCKET`。
2. ロール：`etl`のワークグループでAthena、Glueの表（`glue:UpdateTable`を含む）、S3は`raw/`を読む・`curated/`と`athena-results/`に書く。
3. `aws_lambda_function_event_invoke_config`で、非同期のやり直しを0回。
4. `aws_scheduler_schedule`：`cron(0 6 * * ? *)`・`Asia/Tokyo`。Schedulerのロールは、この関数を呼ぶだけ。
5. LambdaのErrorsのアラームと、SNSのトピック（メールは変数で）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DATA-003-H2
cd aws/06-data/03-daily/infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform apply -var suffix=02の値
aws lambda invoke --function-name uitho-sakura-daily --cli-binary-format raw-in-base64-out \
  --payload '{"date":"2026-12-22"}' out.json && cat out.json
```

先に`daily_summary`の表を作ります（`sql/athena_daily_summary.sql`を、`etl`のワークグループで流す）。

### 確かめる

実際に動かした結果です。12月23日の分は、`make_sales.py --days 357`で作り、わざと壊して置きました。

| 試したこと | 結果 |
|---|---|
| 12月22日を2回集計 | 2回とも成功（16秒・13秒）。16,345行のまま |
| 12月23日：S005の1行の金額を1,000円増やし、別の1行を2回入れた | 失敗・3秒。問題3件（POSと合わない、金額の式が合わない、同じ`sale_id`） |
| 正しいファイルに置き直して実行 | 成功・11秒 |
| 失敗の後のアラーム | 3分ほどで`ALARM`になった |
| 2分後に1回だけ動くスケジュール（`at(…)`）を作る | 時刻どおりに起動し、前日を集計。終わったスケジュールは自動で消えた |

壊れたS005のときのログです。

```text
{"severity": "ERROR", "message": "2026-12-23: 届いたデータに問題があるので、集計しない",
 "issues": ["S005: 件数・合計が POS と合わない（届いた 512件・744022円、POS 511件・741780円）",
            "S005: 金額 ≠ 数量×単価−値引き の行が 1件", "S005: 同じ sale_id の行がある（1件）"]}
```

!!! question "考えてみよう　`CA01-DATA-003-Q2`"

    いまの品質チェックは、POSが送る`control`と比べています。

    - POSの不具合で、売上のCSVと`control`の両方が同じように間違っていたら、このチェックで気づけますか。
    - 「いつもと違う」ことに気づくには、ほかにどんなチェックが考えられますか（前の週の同じ曜日、店の大きさ、など）。誤って止めすぎないためには、何に気をつけますか。

## Claudeと答え合わせしよう

```text
CA01-DATA-003-H1
engines.py の AthenaEngine.load_day で、DELETE の直後に Lambda が止まったら、表はどうなるか。次の朝のジョブで直るか、一緒にたどってください。
```

!!! essential "ここが大事"

    - 自動にするなら、確かめるのも自動に。POSの件数と合計と照合し、合わなければ集計しない
    - 集計は「その日を消してから入れる」。何回動いても1日分。途中で止まっても、もう一度動かせば直る
    - データの問題はやり直さない。失敗として終え、アラームで人に知らせる
    - Schedulerの時刻帯は`Asia/Tokyo`と書く。書かないとUTC

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| AthenaのINSERTで権限のエラー | Lambdaのロールに`glue:UpdateTable`と、`curated/*`への書き込みがあるか |
| 同じ日の行が2倍になる | `INSERT`の前に、その日を`DELETE`しているか |
| 15時に動いた | 時刻帯を書いたか（書かないとUTCの6時） |

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/06-data/03-daily
(cd infra && terraform destroy -var suffix=02の値)
```

04のレッスンを続けてやらないなら、02の片付けもします。

!!! next "次のレッスン"

    次のレッスンでは、店長は自分の店だけ、会員番号は2人だけ、という権限を作ります。IAMで、見てよい表とファイルの場所を分けます。
