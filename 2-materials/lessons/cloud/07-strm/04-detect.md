---
id: C01-STRM-004
title: 異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム
level: クラウド
area: IoTとストリーミング
required: true
time_min: 240
cost: 10円ほど
clouds: [aws, gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Using Lambda with Kinesis Data Streams"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/with-kinesis.html"
  - title: "Embedded metric format specification（CloudWatch）"
    url: "https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch_Embedded_Metric_Format_Specification.html"
  - title: "Configuring how CloudWatch alarms treat missing data"
    url: "https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/alarms-and-missing-data.html"
  - title: "Push subscriptions（Pub/Sub）"
    url: "https://cloud.google.com/pubsub/docs/push"
  - title: "Log-based metrics overview（Cloud Logging）"
    url: "https://cloud.google.com/logging/docs/logs-based-metrics"
  - title: "Behavior of metric-based alerting policies（Cloud Monitoring）"
    url: "https://cloud.google.com/monitoring/alerts/concepts-indepth"
---

# 異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム

## このページでできるようになること

- 流れてくる値を読む検知役を作り、壊れた値で流れを止めない
- 暑い値だけを、1回だけ数える（冪等にする）
- 「続いたら鳴る」アラームと、「止まったら鳴る」アラームを作れる
- 実際に止めて、何分で鳴るかを測り、条件を直せる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `07-strm/sim/sensor_sim.py` | 最初からある（センサーのシミュレーター） |
| `07-strm/04-detect/detector/rules.py`・`aws_handler.py` | 自分で作る（`C01-STRM-004-H1`） |
| `07-strm/04-detect/infra/` | 自分で作る（`C01-STRM-004-H1`） |
| `07-strm/04-detect/detector/gcp_main.py`・`requirements.txt`・`Procfile` | 自分で作る（`C01-STRM-004-H2`） |
| `07-strm/04-detect/monitoring/`・`deploy_gcp.sh`・`cleanup_gcp.sh` | 自分で作る（`C01-STRM-004-H2`） |

02と03のレッスンで作ったトピックとストリームが、残っている前提です。

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 10円ほど（Kinesisのシャードの時間代が中心） |
| かかる時間 | 作るのは10分ほど。試すのは、暑くなるまで・止まって鳴るまでで1回20分ほど |
| 作るもの | AWS：Lambda1つ、DynamoDBの表1つ、SQS1つ、SNS1つ、アラーム3つ。Google Cloud：Cloud Run1つ、pushのサブスクリプション1つ、ログベースの指標1つ、アラート2つ |

## 案件の場面

!!! case "鳴るまで何分かかるか、測りましたか"

    **代表 日向さん：** 換気扇が止まったら、何分で知らせが来ますか。
    **小野寺さん：** 「35℃以上が2分続いたら」にしたので、2分くらいです。
    **先輩 真壁さん：** それは設定の数字ですね。指標が書かれるまでの遅れや、判定の仕組みで、もっとかかることがあります。実際に暑くして、止めて、測りましょう。お客さまに約束するのは、測った数字です。

## まずイメージをつかもう

!!! analogy "例えると"

    検知役は、**温室を見回る係**です。係は、届いた手紙（値）を1通ずつ読みます。
    - 消印が2分より前の手紙は「昔の話」として、暑くても慌てない
    - 「暑い」と書いた手紙だけ、通し番号を帳面に書いてから数える。同じ番号が来たら数えない
    - 字が読めない手紙は、「読めなかった」と記録して、次の手紙へ進む。読めるまで同じ手紙を見続けると、後ろの手紙がたまる
    - 係が数えた「暑い手紙の数」を、警報の盤（アラーム）が見張る。1分に3通以上が、3分のうち2回あれば、ベルを鳴らす

    **例えが合わないところ：** 見回りの係は1人ですが、Lambda・Cloud Runは同時に何人も動けます。同じ手紙を2人が同時に読むこともあるので、帳面への書き込みは「まだなければ書く」を1回の操作で行います。

```mermaid
flowchart LR
  subgraph aws["AWS"]
    K["Kinesis"] -->|5秒ぶん<br>まとめて| L["Lambda<br>検知役"]
    L -->|暑い値だけ<br>条件付きで書く| DY[("DynamoDB<br>数えた値")]
    L -->|EMF| CW["指標<br>HotReadings"]
    CW --> AL["アラーム<br>3分のうち2回"]
    L -.->|諦めた値| Q["SQS"]
    AL --> SNS["SNS"]
  end
  subgraph gcp["Google Cloud"]
    T["Pub/Sub"] -->|push<br>1件ずつ| R["Cloud Run<br>検知役"]
    R -->|暑い値だけ<br>create| FS[("Firestore")]
    R -->|msg=hot の<br>ログ| LM["ログベースの指標"]
    LM --> AP["アラート<br>棟ごと"]
  end
```

## 仕組みを知ろう

### 1. 判定のルールを、クラウドから切り離す

`rules.py`に、値を読む（`parse`）と判定する（`judge`）を書きます。クラウドのライブラリを使わないので、手元でテストできます。AWSの`aws_handler.py`と、Google Cloudの`gcp_main.py`は、どちらもこれを使います。

| 判定 | 条件 |
|---|---|
| 壊れた値（`BadReading`） | JSONでない、項目がない、時刻が読めない、タイムゾーンがない |
| 遅れ（`late`） | いまより2分以上前に測った値。知らせない（数だけ記録） |
| 暑い（`hot`） | 35℃以上 |
| 重複を見分ける名前（`key`） | `device_id#seq#measured_at` |

### 2. Kinesisを読むLambdaの設定

Lambdaは、シャードごとに値をまとめて受け取ります。関数が失敗すると、既定では同じまとまりを、値が消えるまで読み直し続けます。そのあいだ、そのシャードの後ろの値は読まれません。

| 設定 | この案件の値 | 意味 |
|---|---|---|
| `batch_size`・`maximum_batching_window_in_seconds` | 100件・5秒 | 5秒ぶん溜めてから呼ぶ |
| `bisect_batch_on_function_error` | `true` | 失敗したら半分に分けて、原因の値を探す |
| `maximum_retry_attempts` | 3 | やり直しの回数。既定の`-1`は「ずっと」 |
| `maximum_record_age_in_seconds` | 3600 | 1時間より古い値は諦める |
| `function_response_types` | `ReportBatchItemFailures` | 失敗した値から後だけを読み直す |
| `destination_config.on_failure` | SQS | 諦めた値の記録を残す |
| `parallelization_factor` | 1 | 同じセンサーの順番を保つ |

### 3. 1回だけ数える

DynamoDBの`PutItem`に`attribute_not_exists(k)`の条件を付けると、「まだなければ書く」が1回の操作になります。すでにあれば`ConditionalCheckFailedException`になるので、重複と分かります。Firestoreでは`create`が同じ働きをします（同じ名前の文書があると`AlreadyExists`）。

確かめるのは暑い値だけです。全部の値を書くと、書き込みは月に約930万回です。Firestoreの無料枠（1日2万回）を、大きく超えます。書いた記録は、1日たつと自動で消えます（DynamoDBのTTL、FirestoreのTTL）。

### 4. 指標とアラーム

**AWS：EMF**

Lambdaが、決まった形（`_aws.CloudWatchMetrics`）のJSONをログに書くと、CloudWatchが指標を作ります。`PutMetricData`を呼ぶ必要はありません。指標の時刻は、届いた時刻にします。測った時刻にすると、遅れた値が過去の期間に入り、アラームの判断に間に合いません。

| アラーム | 指標 | 条件 | 値がないとき |
|---|---|---|---|
| 暑い | `HotReadings`の合計 | 1分に3以上が、3分のうち2回 | ふつう（`notBreaching`） |
| 止まった | Kinesisの`IncomingRecords`の合計を`FILL(…, 0)`で | 1分に10未満が、3分続く | 0として数える |
| 読み切れない | SQSのメッセージ数 | 1以上 | ふつう |

何も届かないと、`IncomingRecords`の点そのものがありません。`treat_missing_data = "breaching"`だけに任せると、CloudWatchは少し前の実際の点までさかのぼって判定するため、鳴るのが遅れます。指標の計算（`metric_query`）の`FILL(incoming, 0)`で、点がないところを0にします。

**Google Cloud：ログベースの指標**

Cloud Runの検知役が`{"severity": "ERROR", "msg": "hot", "house": "H05", …}`という1行のJSONを書きます。ログベースの指標で、`msg="hot"`の行を棟（`house`）のラベル付きで数えます。アラートは、棟ごとに「1分に3件以上」が再テストの時間（`duration`）続いたら開きます。

止まったことは、Pub/Subのトピックの`send_message_operation_count`がないこと（`conditionAbsent`）で見ます。応答コード（`response_code`）ごとに系列が分かれるので、合計してから見ます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>冪等（べきとう） | 同じ操作を何回しても、1回と同じ結果になること。ここでは、同じ値を何回受け取っても1回だけ数える |
| <span class="term-star">★</span>EMF | Embedded Metric Format。決まった形のログを書くと、CloudWatchが指標を作る |
| <span class="term-star">★</span>ログベースの指標 | 条件に合うログの行を数えて、Cloud Monitoringの指標にしたもの |
| ☆IteratorAge | Lambdaが読んでいる位置が、どれだけ遅れているか。大きくなり続けたら、読む側が止まっている |

!!! question "考えてみよう　`C01-STRM-004-Q1`"

    検知役のLambdaに、ある値で必ず例外になるバグが入ってしまいました。

    - `maximum_retry_attempts`が既定の`-1`のままだと、何が起きますか。だれの知らせが届かなくなりますか。
    - この設計では、どの設定とコードが、それを防いでいますか。

## 自分で書いてみよう　`C01-STRM-004-H1`

**作るファイル：** `07-strm/04-detect/detector/rules.py`・`aws_handler.py`と`infra/`の4つの`.tf`

<!-- design:07-strm/04-detect/detector/aws_handler.py -->
**判定のルールとAWSの検知役**

1. `rules.py`：
    - `HOT_C = 35.0`・`LATE_S = 120`、`BadReading`、`parse(raw)`
    - `judge(r, now)`（`key`・`house`・`hot`・`late`・`future`・`delay_s`）
2. `aws_handler.py`：
    - 値ごとに`parse`。`BadReading`は記録して次へ
    - 遅れは数だけ、暑い値は`first_time`（条件付きの`PutItem`）で初めてなら数え、ログに`ALERT`
    - 予期しない失敗は、その値の`sequenceNumber`を`batchItemFailures`に入れて止める
    - 最後に、棟ごとの数をEMFで書く（次元は`House`と、なし）
3. `infra/main.tf`：
    - 03のストリームを`data "aws_kinesis_stream"`で読む
    - DynamoDBの表（オンデマンド、TTL）とSQS
    - Lambdaとロール（ストリームの読み取り・`kms:Decrypt`・表への書き込み・SQSの送信）
    - イベントソースマッピング（上の表の設定）
    - SNSと3つのアラーム
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-STRM-004-H1
cd 07-strm/04-detect/infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform apply
```

## 自分で書いてみよう　`C01-STRM-004-H2`

**作るファイル：** `07-strm/04-detect/detector/`の`gcp_main.py`などと、`monitoring/`の3つ、`deploy_gcp.sh`・`cleanup_gcp.sh`

`detector/`には、`requirements.txt`・`Procfile`・`.python-version`も置きます。

<!-- design:07-strm/04-detect/deploy_gcp.sh -->
**Google Cloudの検知役とアラート**

1. `gcp_main.py`（Flask）：pushのJSONから`message.data`を取り出して`parse`。
    - 壊れた値は記録して204
    - 遅れは記録だけ。暑い値はFirestoreの`create`で初めてなら、`severity: ERROR`・`msg: hot`のログ
    - 予期しない失敗は例外のまま（500になり、Pub/Subが送り直す）
2. `monitoring/hot_metric.yaml`：ログベースの指標`uitho-hinata-hot`（`house`のラベル）。
3. `monitoring/hot_policy.json`：棟ごとに1分の合計が2より大きい、再テスト60秒。
4. `monitoring/silent_policy.json`：トピックの送信の合計がない、120秒。
5. `deploy_gcp.sh`：
    - 検知役のサービスアカウント（`datastore.user`・`logging.logWriter`）と、pushで呼ぶサービスアカウント
    - FirestoreのTTL、Cloud Run（認証が必要・最大3台）、呼ぶ役に`run.invoker`
    - pushのサブスクリプション（IDトークン付き、10〜600秒の間隔で送り直し、5回でデッドレター）
    - 指標とアラート（同じ名前があれば作らない）
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-STRM-004-H2
cd 07-strm/04-detect
PROJECT_ID=自分のプロジェクトID bash deploy_gcp.sh
```

試すときは、両方のクラウドへ同時に送ります。

```bash
cd ../sim
F="--minutes 7 --speed 1 --heat H05 --offline H09-N1 --flaky H02-N3 --skew H07-N2:+90 --dup-rate 0.02"
python sensor_sim.py $F --sink pubsub --topic projects/自分のプロジェクトID/topics/uitho-hinata-readings &
python sensor_sim.py $F --sink kinesis --stream uitho-hinata-readings &
wait
```

### 確かめる

実際に試した結果です。1回目の結果から設定を直し、2回目で確かめました。

**1回目（直す前）**

| 確かめたこと | AWS | Google Cloud |
|---|---|---|
| 最初の暑い値から、知らせまで | 約2分（12:10:06 → 12:12:12） | 約6分（12:10ごろ → 12:16:21）。要件の5分を超えた |
| 重複チェックの表への書き込み | 全部の値（1,896件） | 全部の値 |
| Lambdaの1回の時間 | 平均577ミリ秒 | – |
| 止まってから、知らせまで | 約15分（5分の期間1回） | 約12分半（途絶え5分） |
| 気づいたこと | – | 「止まった」が、昔の失敗の系列（`response_code=invalid_argument`）の途絶えで開いた |

**直したこと**

- 重複を確かめるのは、暑い値だけにした
- Google Cloudの暑さのアラートの再テストを、120秒から60秒にした
- 止まったアラート：AWSは`FILL(…, 0)`で1分ごと3回、Google Cloudは応答コードを合計した
- 2回目の試験で、暑い値が0件になった。シミュレーターを起動し直すと`seq`が1に戻り、1回目の記録とぶつかって、すべて重複と判断されていた。重複を見分ける名前に`measured_at`を足した

**3回目（直した後）**

| 確かめたこと | AWS | Google Cloud |
|---|---|---|
| 最初の暑い値から、知らせまで | 1分42秒（12:53:30 → 12:55:12） | 4分48秒（12:53:40 → 12:58:28） |
| 暑い値・重複と判断した値 | 65件・2件 | 65件 |
| 重複チェックの表への書き込み | 65件（暑い値だけ） | 暑い値だけ |
| Lambdaの1回の時間 | 平均25ミリ秒 | – |
| 止まってから、知らせまで | 4分36秒（12:57:19 → 13:01:55） | 12分45秒（12:57:19 → 13:10:04）。指標が数分遅れて書かれるため、これより短くはしにくい |

途中で試した設定の結果も残します。

| 設定 | 結果 |
|---|---|
| AWS：1分の期間3回、`FILL`なし | 止まってから約8分半 |
| Google Cloud：途絶え2分 | 値が流れ始めた直後にも開いた（指標が数分遅れて書かれるため） |

Cloud Runは、1,925回呼ばれて、課金の対象になった時間は合計16秒でした（1回約8ミリ秒）。1か月の933万回でも、約7.5万秒で無料枠の中です。

!!! question "考えてみよう　`C01-STRM-004-Q2`"

    「全部止まったら、すぐ知りたい」という要望に、最初の設定（5分の期間1回、途絶え5分）では、止まってから鳴るまで12〜15分かかりました。

    - なぜ、設定した5分より、ずっと長くかかったのでしょうか。AWSとGoogle Cloudのそれぞれで考えよう。
    - もっと早く気づくには、どんな方法がありますか。早くすると、何が困りますか。

## Claudeと答え合わせしよう

```text
C01-STRM-004-H1
aws_handler.py を見て、同じ暑い値が「親機の送り直し」で2回、別々のまとまりで届いたとき、DynamoDB と指標がどうなるか一緒にたどってください。
```

!!! essential "ここが大事"

    - 判定のルールは、クラウドから切り離して手元でテストできるようにする
    - 直らない値は記録して先へ進む。一時的な失敗だけ、その値から読み直す
    - 1回だけ数えるのは、数える値だけ。「まだなければ書く」を1回の操作で
    - 指標の時刻は届いた時刻に。遅れた値では鳴らさない
    - 設定の数字ではなく、実際に暑くして・止めて測った時間を約束する

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Lambdaが呼ばれない | イベントソースマッピングの状態。`starting_position`が`LATEST`なら、作ったあとに送った値だけ読む |
| `AccessDeniedException`（KMS） | ストリームの暗号化を解く`kms:Decrypt`があるか |
| Cloud Runが403 | pushのサービスアカウントに、`run.invoker`を付けたか |
| ログベースの指標が0のまま | ログが1行のJSON（`jsonPayload`）になっているか。`msg`の綴り |
| 止まったアラートが、関係ない系列で鳴る | 応答コードごとの系列を、合計してから見ているか |

## 片付け

07章で作ったものを、すべて消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/07-strm
P=自分のプロジェクトID
(cd 04-detect && PROJECT_ID=$P bash cleanup_gcp.sh)
(cd 04-detect/infra && terraform destroy)
(cd 03-kinesis/infra && terraform destroy -var suffix=作ったときの値)
(cd 02-pubsub && PROJECT_ID=$P bash cleanup_gcp.sh)
gcloud pubsub topics list; gcloud run services list; bq ls
aws kinesis list-streams; aws s3 ls | grep uitho-hinata; aws cloudwatch describe-alarms --alarm-name-prefix uitho-hinata
```

最後のコマンドで、`uitho-hinata`のものが残っていないことを確かめます。

!!! next "次の章"

    08章では、こもれび珈琲チェーンの売上から、需要を予測する機械学習の仕組みを作ります。
