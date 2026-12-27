---
id: CG01-STRM-002
title: Pub/Subで受ける：スキーマ・BigQueryサブスクリプション
level: クラウド
area: IoTとストリーミング
required: true
time_min: 180
cost: 無料枠の中
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "BigQuery subscriptions（Pub/Sub）"
    url: "https://cloud.google.com/pubsub/docs/bigquery"
  - title: "Create BigQuery subscriptions（Pub/Sub）"
    url: "https://cloud.google.com/pubsub/docs/create-bigquery-subscription"
  - title: "Schemas for topics（Pub/Sub）"
    url: "https://cloud.google.com/pubsub/docs/schemas"
  - title: "Dead-letter topics（Pub/Sub）"
    url: "https://cloud.google.com/pubsub/docs/handling-failures"
  - title: "Pub/Sub pricing"
    url: "https://cloud.google.com/pubsub/pricing"
---

# Pub/Subで受ける：スキーマ・BigQueryサブスクリプション

## このページでできるようになること

- トピックにスキーマを付け、形の合わない値を送る時点で断れる
- BigQueryサブスクリプションで、コードを書かずに値を表へ書ける
- 書けなかった値を、理由つきでデッドレターに分けられる
- 重複を除くビューと、センサーの健康診断のクエリを書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/07-strm/sim/sensor_sim.py` | 最初からある（センサーのシミュレーター） |
| `gcp/07-strm/02-pubsub/sensor.avsc`・`sql/01_readings.sql`・`sql/02_readings_clean.sql` | 自分で作る（`CG01-STRM-002-H1`） |
| `gcp/07-strm/02-pubsub/setup.sh`・`cleanup.sh` | 自分で作る（`CG01-STRM-002-H1`） |
| `gcp/07-strm/02-pubsub/sql/03_device_health.sql` | 自分で作る（`CG01-STRM-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料枠の中（このレッスンで送るのは数千件・1MBほど） |
| かかる時間 | 作るのは数分。シミュレーターを本物の速さで動かすと、1回6分 |
| 作るもの | Pub/Subのスキーマ1つ、トピック2つ、サブスクリプション2つ。BigQueryのデータセット1つ、表1つ、ビュー1つ |

シミュレーターを動かすには、PythonのPub/Subのライブラリが要ります。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
pip install google-cloud-pubsub
python 1-workspace/gcp/07-strm/sim/sensor_sim.py --minutes 1 --speed 0 | head -3
```

!!! mydiagram "今回作るアーキテクチャ"

    07章の最初のレッスンで描いた自分の構成図（`gcp/07-strm/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の上の道（スキーマつきのトピック・BigQuery サブスクリプション・BigQuery）です
    - 図の BigQuery の矢印に、どの時刻で分けるかを書きこもう

## 案件の場面

!!! case "まずは、全部の値を取りこぼさずに貯めたい"

    **栽培担当 森さん：** 値をためておく仕組みが、まず欲しいです。あとで、品種ごとの育ち方と比べたいので。
    **先輩 真壁さん：** 受け口はPub/Subにします。届いた値を表へ書くだけなら、コードは要りません。BigQueryサブスクリプションが、Pub/Subから直接書いてくれます。
    **小野寺さん：** 文字化けした値は、どうなりますか。
    **先輩 真壁さん：** 形がまったく違う値は、受け口で断ります。形は合っているのに書けない値は、理由をつけて別の場所に分けます。

## まずイメージをつかもう

!!! analogy "例えると"

    Pub/Subは、**農園の集荷場**です。

    - 集荷場の入口に、箱の形の見本（スキーマ）を置く。形の違う箱は、その場で断る
    - BigQueryサブスクリプションは、集荷場から倉庫（表）へ運ぶベルトコンベア。人（コード）は要らない
    - 倉庫に入らない箱（日付の欄が読めない）は、5回試したら「戻り箱置き場」（デッドレター）へ。理由の札を付けて

    **例えが合わないところ：** 本物の集荷場では、同じ箱が2回届くことはまずありません。Pub/Subは「少なくとも1回」届けるので、同じ値が2回、表に入ることがあります。

```mermaid
flowchart LR
  S["センサー<br>（シミュレーター）"] -->|JSON| T["トピック<br>スキーマ付き"]
  T --> B["BigQuery<br>サブスクリプション"]
  B --> R[("readings<br>測った日で分ける")]
  B -.->|書けない値<br>5回まで| D["デッドレター<br>トピック"]
  D --> H["保管用の<br>サブスクリプション"]
  R --> V["readings_clean<br>重複を除くビュー"]
```

## 仕組みを知ろう

### 1. スキーマで、受け口で断る

トピックにAvroのスキーマを付けると、スキーマに合わないメッセージは送る時点で断られます（送った側にエラーが返ります）。センサーの値はJSONで送るので、`--message-encoding JSON`にします。

実際に、項目の足りないJSONを送ると、送る時点で`INVALID_JSON_AVRO_MESSAGE`のエラーになりました。

### 2. BigQueryサブスクリプション

サブスクリプションの種類の1つで、受け取ったメッセージを、そのままBigQueryの表に書きます。

| 設定 | 意味 |
|---|---|
| `--use-table-schema` | JSONの項目を、表の同じ名前の列に書く |
| `--use-topic-schema` | トピックのスキーマの項目を、表の列に書く |
| どちらも付けない | メッセージの中身を、`data`という1つの列に書く |
| `--write-metadata` | `subscription_name`・`message_id`・`publish_time`・`attributes`の列も書く |

`publish_time`は、Pub/Subがメッセージを受け取った時刻（処理時刻）です。センサーの`measured_at`（イベント時刻）と並べると、届くまでの遅れが分かります。

書き込むのは、Pub/Subのサービスエージェント（`service-プロジェクト番号@gcp-sa-pubsub.iam.gserviceaccount.com`）です。この表だけの`bigquery.dataEditor`を付けます。

### 3. 書けない値は、デッドレターへ

スキーマには合っていても、表に書けない値があります。たとえば`measured_at`が「きのうの夜」なら、文字列としては正しいので受け口は通ります。しかし、表の`TIMESTAMP`の列には書けません。

書けないメッセージは受け取り済みにならず、間隔を空けて送り直されます。デッドレターのトピックを付けると、決めた回数（5回）で諦め、理由を付けてそこへ移します。

### 4. 重複を除くビュー

Pub/Subの配達は「少なくとも1回」です。BigQueryサブスクリプションも同じです。1つのメッセージを、2回書くこともあります。さらにセンサー（親機）も、返事が届かなければ送り直します。送り直された値は別のメッセージなので、`message_id`は変わります。

そこで、値の中身の`device_id`と`seq`（センサーごとに増える番号）で見分けます。`ROW_NUMBER()`で同じ値に番号を振り、1番だけを残すビューにします。

`PARTITION BY`には`measured_at`も入れます。理由は2つあります。

- `seq`は、センサーの再起動で1に戻る。`measured_at`があれば、再起動の前と後の値がぶつからない（送り直しなら`measured_at`も同じ）
- 使う側が`WHERE measured_at >= …`と書いたとき、その条件が表まで届く。入れないと、`require_partition_filter`で断られる

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>イベント時刻 | 出来事が起きた時刻。ここではセンサーが測った時刻（`measured_at`） |
| <span class="term-star">★</span>処理時刻 | 仕組みが値を受け取った時刻。ここではPub/Subの`publish_time` |
| <span class="term-star">★</span>BigQueryサブスクリプション | Pub/Subが、受け取ったメッセージを直接BigQueryの表に書くサブスクリプション |
| ☆スキーマ（Pub/Sub） | トピックに付ける、メッセージの形の決まり。合わないメッセージは送る時点で断られる |

!!! question "考えてみよう　`CG01-STRM-002-Q1`"

    来年、センサーの新しい型が入り、`light_lux`（明るさ）の項目が増えます。古いセンサーは、しばらく今の形のまま送り続けます。

    - スキーマ・表・BigQueryサブスクリプションは、それぞれどう変えますか。どの順番で変えますか。
    - 順番を間違えると、何が起きますか。

## 自分で書いてみよう　`CG01-STRM-002-H1`

**作るファイル：** `gcp/07-strm/02-pubsub/`の`sensor.avsc`、`sql/`の2つ、`setup.sh`・`cleanup.sh`

<!-- design:gcp/07-strm/02-pubsub/setup.sh -->
**受け口と置き場所の設計**

1. `sensor.avsc`：`sensor_sample.json`の9つの項目のAvroのスキーマ（`seq`・`co2_ppm`は`long`、温度などは`double`、`measured_at`は`string`）。
2. `sql/01_readings.sql`：
    - データセット`uitho_hinata`（東京）と表`readings`
    - センサーの9つの列（`measured_at`は`TIMESTAMP`）と、`write_metadata`の4つの列
    - `PARTITION BY DATE(measured_at)`・`CLUSTER BY house_id, device_id`
    - `require_partition_filter = TRUE`・`partition_expiration_days = 730`
3. `sql/02_readings_clean.sql`：`device_id, seq, measured_at`ごとに`publish_time`の順で番号を振り、1番だけ。`delay_s`（`publish_time`と`measured_at`の差）も出す。
4. `setup.sh`：
    - スキーマ付きのトピック、表とビュー
    - デッドレターのトピックと、中身を残す保管用のサブスクリプション（7日）
    - Pub/Subのサービスエージェントに、表だけの`dataEditor`と、デッドレターのトピックへの`pubsub.publisher`
    - BigQueryサブスクリプション（`--use-table-schema --write-metadata`、デッドレターは5回）
5. `cleanup.sh`：作ったものをすべて消す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-STRM-002-H1
cd gcp/07-strm/02-pubsub
PROJECT_ID=自分のプロジェクトID bash setup.sh
```

BigQueryのクエリは、`bq --location asia-northeast1 query …`のように、場所を付けて流します。付けないと、データセットを作る文が「場所が合わない」というエラーになることがあります。

シミュレーターから送ります。`--speed 1`は本物の速さで、6分かかります。

```bash
cd ../sim
python sensor_sim.py --minutes 6 --speed 1 --heat H05 --offline H09-N1 \
  --flaky H02-N3 --skew H07-N2:+90 --dup-rate 0.02 \
  --sink pubsub --topic projects/自分のプロジェクトID/topics/uitho-hinata-readings
```

!!! tip "認証のエラーが出たら"

    シミュレーターは、`gcloud auth application-default login`で作る認証情報（ADC）を使います。ADCがなければ、`gcloud auth print-access-token`のトークンを借ります（1時間で切れます）。

## 自分で書いてみよう　`CG01-STRM-002-H2`

**作るファイル：** `gcp/07-strm/02-pubsub/sql/03_device_health.sql`

<!-- design:gcp/07-strm/02-pubsub/sql/03_device_health.sql -->
**センサーの健康診断**

`readings_clean`から、直近24時間をセンサーごとにまとめます。

- `last_seen`（最後に測った時刻）と`silent_s`（いまから何秒、値が来ていないか）
- `p95_delay_s`：遅れの95%の値。平均だと、まとめて遅れる棟が埋もれる
- `ahead_s`：遅れがマイナスなら、センサーの時計が進んでいる
- `min_battery_v`：電池の電圧の一番低い値
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-STRM-002-H2
```

### 確かめる

実際に試した結果です（本物の速さで6分）。

| 確かめたこと | 結果 |
|---|---|
| 送った数 | 1,289通（1,248件 ＋ 送り直し23件 ＋ 遅れてまとめて18件） |
| 表の行数・重複を除いた行数 | 1,289行・1,266行 |
| ふつうのセンサーの遅れ | 0秒（95%の値も0秒） |
| 電波の弱いH02-N3 | 最大179秒の遅れ。30秒を超えたのは15件 |
| 時計が90秒進んだH07-N2 | 遅れがマイナス90秒 |
| 止まったH09-N1 | ほかより5分早く、値が来なくなった（`silent_s`の差が300秒） |
| H05の最高温度 | 38.5℃ |
| 項目の足りないJSONを送る | 送る時点で`INVALID_JSON_AVRO_MESSAGE` |
| `measured_at`が「きのうの夜」の値 | 5回試したあと、デッドレターへ。理由は`Table Schema Field: measured_at is not compatible`、届くまで約90秒 |
| `PARTITION BY`に`measured_at`がないビュー | 日付で絞っても`Cannot query over table … without a filter`で断られた |

!!! question "考えてみよう　`CG01-STRM-002-Q2`"

    デッドレターの保管用のサブスクリプションに、毎日数件ずつ値がたまっています。

    - だれが、いつ、何を見ますか。放っておくと、何が起きますか。
    - 原因を直したあと、たまった値を表に入れ直すには、どうしますか。

## Claudeと答え合わせしよう

```text
CG01-STRM-002-H1
02_readings_clean.sql を見て、同じ値が「送り直し」と「Pub/Sub の重複配達」の両方で3回届いたら、ビューで何行になるか一緒にたどってください。
```

!!! essential "ここが大事"

    - 形のまったく違う値は、受け口（スキーマ）で断る。書けない値は、理由つきでデッドレターへ
    - 表へ書くだけなら、BigQueryサブスクリプションでコードは要らない
    - 測った時刻（イベント時刻）と届いた時刻（処理時刻）の両方を残す
    - 重複は`message_id`ではなく、値の中身（`device_id`・`seq`・`measured_at`）で見分ける
    - ビューの`PARTITION BY`に、日付の列を入れて、絞り込みを表まで届かせる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 表に1行も入らない | サービスエージェントに、表の`dataEditor`を付けたか。サブスクリプションの状態（`bigqueryConfig.state`） |
| `Location … is not consistent` | `bq`に`--location asia-northeast1`を付けたか |
| 送る時点でエラー | JSONの項目の名前と型が、スキーマと合っているか |
| デッドレターに移らない | サービスエージェントが、デッドレターのトピックに送れるか（`pubsub.publisher`）。元のサブスクリプションの`pubsub.subscriber`もあるか |

## 片付け

04のレッスンで、このトピックを使います。04まで進むなら、ここでは消しません。終わったら、04の片付けのあとに消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/07-strm/02-pubsub
PROJECT_ID=自分のプロジェクトID bash cleanup.sh
bq ls; gcloud pubsub topics list
```

!!! next "次のレッスン"

    次は、受けた値から異常を見つけて知らせます。重複を数えない検知役（Cloud Run）と、続いたら鳴るアラート（Cloud Monitoring）を作ります。
