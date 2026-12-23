---
id: C01-DATA-004
title: 毎朝の集計を自動化する：品質チェックと、やり直せる集計
level: クラウド
area: データ分析基盤
required: true
time_min: 240
cost: 1円未満（Cloud Schedulerは3つまで無料、EventBridge Schedulerは月1,400万回まで無料）
clouds: [aws, gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Execute jobs on a schedule（Cloud Run）"
    url: "https://cloud.google.com/run/docs/execute/jobs-on-schedule"
  - title: "Cloud Scheduler pricing"
    url: "https://cloud.google.com/scheduler/pricing"
  - title: "Multi-statement transactions（BigQuery）"
    url: "https://cloud.google.com/bigquery/docs/transactions"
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
- 何回動いても同じ結果になる集計（その日を消してから入れる）を、BigQueryとAthenaで作れる
- Cloud Run ジョブとCloud Scheduler、LambdaとEventBridge Schedulerで、毎朝6時に動かせる
- やり直すべき失敗と、人が確かめるべき失敗を分け、失敗に気づく仕組みを付けられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `06-data/04-daily/job/checks.py`・`engines.py`・`main.py` | 自分で作る（`C01-DATA-004-H1`） |
| `06-data/04-daily/job/requirements.txt`・`Dockerfile` | 自分で作る（Cloud Run ジョブ用） |
| `06-data/04-daily/sql/` | 自分で作る（日別の集計の表） |
| `06-data/04-daily/infra/`・`deploy_gcp.sh`・`cleanup_gcp.sh` | 自分で作る（`C01-DATA-004-H2`） |

02のレッスン（BigQuery）と03のレッスン（Athena）のデータが、残っている前提です。片付けてしまったときは、もう一度作ってから始めます。

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1円未満。Cloud Schedulerは請求先アカウントごとに3つまで無料。EventBridge Schedulerは月1,400万回まで無料。1回の集計で読むのは数MB |
| かかる時間 | `deploy_gcp.sh`は1分ほど（コンテナのビルドを含む）。`terraform apply`は1分ほど |
| 作るもの | Google Cloud：Cloud Run ジョブ、Cloud Scheduler、サービスアカウント2つ。AWS：Lambda、EventBridge Scheduler、アラーム、SNSのトピック |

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
  T["毎朝6時（日本時間）<br>Cloud Scheduler / EventBridge Scheduler"] --> J["ジョブ（前日の分）"]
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

| | 方法 | 途中で落ちたら |
|---|---|---|
| BigQuery | `BEGIN TRANSACTION`の中で、`DELETE`してから`INSERT` | 全部が取り消される（消しただけ、にならない） |
| Athena（Iceberg） | `DELETE`してから`INSERT`（文ごとに確定） | 消しただけで止まることがある。もう一度動かせば直る |

AthenaのIcebergで、同じ日を`INSERT`だけで2回入れると、16,345行が32,690行になりました。`DELETE`してから入れると、16,345行のままでした。

### 3. やり直す失敗と、やり直さない失敗

| 失敗 | 例 | どうするか |
|---|---|---|
| データの問題 | 店が届いていない、合計が合わない | やり直さない。失敗として終え、人が確かめる |
| 一時的な失敗 | 呼び出しの混雑 | Schedulerが、呼び出しをやり直す |

データの問題は、何度動かしても同じです。Cloud Run ジョブは`--max-retries 0`、Lambdaは非同期のやり直しを0回にします。失敗は、ジョブの状態（Google Cloud）と、LambdaのErrorsのアラーム（AWS）で気づきます。

### 4. 毎朝6時に動かす

| | 仕組み | 時刻帯 | 呼び方 |
|---|---|---|---|
| Google Cloud | Cloud Scheduler → Cloud Run ジョブ | `--time-zone Asia/Tokyo` | `…/jobs/ジョブ名:run`をPOST（サービスアカウントのOAuth） |
| AWS | EventBridge Scheduler → Lambda | `schedule_expression_timezone = "Asia/Tokyo"` | Schedulerのロールが`lambda:InvokeFunction` |

時刻帯を書かないと、UTCの6時（日本時間の15時）に動きます。ジョブは、日付を渡されなければ「日本時間の前日」を集計します。届くのが遅れた日の分は、日付を渡して手で動かします。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>データ品質チェック | データを使う前に、欠け・重複・食い違いがないかを確かめること |
| <span class="term-star">★</span>冪等（べきとう） | 何回動かしても、1回動かしたのと同じ結果になること |
| ☆照合（コントロールトータル） | 別に送られた件数や合計と、届いたデータを突き合わせること |
| ☆Cloud Run ジョブ | リクエストを待たず、最後まで動いて終わる処理を、コンテナで動かす仕組み |

!!! question "考えてみよう　`C01-DATA-004-Q1`"

    ある朝、S017の店だけCSVが届かず、集計が止まりました。店に確かめると、POSの故障で、届くのは明日の昼だそうです。

    - 39店分だけで、今朝の数字を出すべきですか。だれが、何をもとに決めますか。
    - 出すと決めたとき、仕組みのどこを変えますか。明日S017が届いたら、どうしますか。

## 自分で書いてみよう　`C01-DATA-004-H1`

**作るファイル：** `06-data/04-daily/job/checks.py`・`engines.py`・`main.py`

<!-- design:06-data/04-daily/job/main.py -->
**ジョブの設計**

1. `checks.py`（クラウドに依存しない）：
    - `parse_control(text)`：`store_id,lines,amount`のCSVを、数にして返す
    - `compare(stats, control, expected_stores)`：問題の文の一覧を返す。空なら集計してよい
2. `engines.py`：
    - `BigQueryEngine`と`AthenaEngine`。どちらも`read_control`・`stores`・`raw_stats`・`load_day`を持つ
    - `raw_stats`：店ごとの`lines`・`amount`・`bad_amount`・`ids`・`bad_date`（1回のクエリで）
    - `load_day`：その日を`DELETE`してから`INSERT`（`sales`と`daily_summary`）。BigQueryはトランザクションの中で
    - BigQueryのジョブに`maximum_bytes_billed`
3. `main.py`：
    - `run(day, engine)`：`control`を読めなければ、または問題があれば、ログ（`severity: ERROR`と問題の一覧）を出して`QualityError`
    - 問題がなければ`load_day`を1回呼び、`{"day", "stores", "lines"}`を返す
    - Lambdaの入口`handler`と、Cloud Run ジョブの入口（`QualityError`なら終了コード1）
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-DATA-004-H1
```

## 自分で書いてみよう　`C01-DATA-004-H2`

**作るファイル：** `06-data/04-daily/infra/`の4つの`.tf`と、`deploy_gcp.sh`・`cleanup_gcp.sh`

<!-- design:06-data/04-daily/infra/main.tf -->
**`main.tf`と`deploy_gcp.sh`の設計**

1. AWS（`main.tf`）：
    - `job/`の3つのファイルをzipにしたLambda（Python 3.13・arm64・タイムアウト300秒）。環境変数で`ENGINE=athena`ほか
    - ロール：`etl`のワークグループでAthena、Glueの表（`glue:UpdateTable`を含む）、S3は`raw/`を読む・`curated/`と`athena-results/`に書く
    - `aws_lambda_function_event_invoke_config`で、非同期のやり直しを0回
    - `aws_scheduler_schedule`：`cron(0 6 * * ? *)`・`Asia/Tokyo`。Schedulerのロールは、この関数を呼ぶだけ
    - LambdaのErrorsのアラームと、SNSのトピック（メールは変数で）
2. Google Cloud（`deploy_gcp.sh`）：
    - 日別の集計の表を作る。サービスアカウント2つ（ジョブ用・Scheduler用）
    - ジョブ用：プロジェクトの`bigquery.jobUser`、`GRANT … ON SCHEMA uitho_sakura`で`dataEditor`、バケットの`objectViewer`
    - `gcloud run jobs deploy --source job --max-retries 0`
    - Scheduler用に、このジョブの`run.invoker`。`gcloud scheduler jobs create http`（`--time-zone Asia/Tokyo`・`…:run`のURI・`--oauth-service-account-email`）
3. `cleanup_gcp.sh`：Scheduler、ジョブ、権限、サービスアカウント。ビルドのときに自動で作られたものも。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-DATA-004-H2
cd 06-data/04-daily
PROJECT_ID=自分のプロジェクトID SUFFIX=02の値 bash deploy_gcp.sh
gcloud run jobs execute uitho-sakura-daily --region asia-northeast1 --wait \
  --update-env-vars TARGET_DATE=2026-12-22
cd infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform apply -var suffix=03の値
aws lambda invoke --function-name uitho-sakura-daily --cli-binary-format raw-in-base64-out \
  --payload '{"date":"2026-12-22"}' out.json && cat out.json
```

AWSでは、先に`daily_summary`の表を作ります（`sql/athena_daily_summary.sql`を、`etl`のワークグループで流す）。

### 確かめる

実際に動かした結果です。12月23日の分は、`make_sales.py --days 357`で作り、わざと壊して置きました。

**Google Cloud（Cloud Run ジョブ）**

| 試したこと | 結果 |
|---|---|
| 12月22日をもう一度集計（すでに入っている） | 成功・35秒。`sales`の12月22日は16,345行のまま |
| 12月23日：S017のCSVを置かずに実行 | 失敗・20秒。ログに`S017: 売上の CSV が届いていない` |
| S017を置いてから、もう一度実行 | 成功・37秒。日別の集計は40店・17,769行・25,852,723円（POSの合計と一致） |
| `gcloud scheduler jobs run`で、Schedulerから動かす | 日付なしで起動し、前日（12月22日）を集計して成功 |

**AWS（Lambda）**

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

!!! question "考えてみよう　`C01-DATA-004-Q2`"

    いまの品質チェックは、POSが送る`control`と比べています。

    - POSの不具合で、売上のCSVと`control`の両方が同じように間違っていたら、このチェックで気づけますか。
    - 「いつもと違う」ことに気づくには、ほかにどんなチェックが考えられますか（前の週の同じ曜日、店の大きさ、など）。誤って止めすぎないためには、何に気をつけますか。

## Claudeと答え合わせしよう

```text
C01-DATA-004-H1
engines.py の AthenaEngine.load_day で、DELETE の直後に Lambda が止まったら、表はどうなるか。次の朝のジョブで直るか、一緒にたどってください。
```

!!! essential "ここが大事"

    - 自動にするなら、確かめるのも自動に。POSの件数と合計と照合し、合わなければ集計しない
    - 集計は「その日を消してから入れる」。何回動いても1日分。BigQueryはトランザクションでまとめる
    - データの問題はやり直さない。失敗として終え、アラームで人に知らせる
    - Schedulerの時刻帯は`Asia/Tokyo`と書く。書かないとUTC

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Cloud Run ジョブで`Access Denied`（BigQuery） | ジョブのサービスアカウントに、プロジェクトの`bigquery.jobUser`と、データセットの`dataEditor`があるか |
| Schedulerから起動されない（Google Cloud） | Scheduler用のサービスアカウントに、ジョブの`run.invoker`があるか。URIが`…/jobs/ジョブ名:run`か |
| AthenaのINSERTで権限のエラー | Lambdaのロールに`glue:UpdateTable`と、`curated/*`への書き込みがあるか |
| 同じ日の行が2倍になる | `INSERT`の前に、その日を`DELETE`しているか |
| 15時に動いた | 時刻帯を書いたか（書かないとUTCの6時） |

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/06-data/04-daily
PROJECT_ID=自分のプロジェクトID bash cleanup_gcp.sh
(cd infra && terraform destroy -var suffix=03の値)
```

05のレッスンを続けてやらないなら、02と03の片付けもします。

!!! next "次のレッスン"

    次のレッスンでは、店長は自分の店だけ、会員番号は2人だけ、という権限を作ります。BigQueryの承認済みビューと、AWSのIAMで、見てよい行と列を分けます。
