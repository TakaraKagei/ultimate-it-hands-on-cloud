---
id: CA01-STRM-002
title: Kinesisで受ける：Data Streams・Firehoseの動的パーティション
level: クラウド
area: IoTとストリーミング
required: true
time_min: 180
cost: 10円ほど（Kinesisの1シャードを数時間）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Quotas and limits（Amazon Kinesis Data Streams）"
    url: "https://docs.aws.amazon.com/streams/latest/dev/service-sizes-and-limits.html"
  - title: "Partition streaming data in Amazon Data Firehose（dynamic partitioning）"
    url: "https://docs.aws.amazon.com/firehose/latest/dev/dynamic-partitioning.html"
  - title: "Handle errors with dynamic partitioning（Firehose）"
    url: "https://docs.aws.amazon.com/firehose/latest/dev/dynamic-partitioning-error-handling.html"
  - title: "Amazon Data Firehose pricing"
    url: "https://aws.amazon.com/firehose/pricing/"
  - title: "Amazon Kinesis Data Streams pricing"
    url: "https://aws.amazon.com/kinesis/data-streams/pricing/"
---

# Kinesisで受ける：Data Streams・Firehoseの動的パーティション

## このページでできるようになること

- 量からシャードの数を決め、プロビジョンドとオンデマンドを選べる
- パーティションキーで、同じセンサーの値の順番を保てる
- Firehoseの動的パーティションで、測った日・棟ごとにS3へ書ける
- バッファの長さが、新しさとファイルの数（料金）を決めることを説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/07-strm/sim/sensor_sim.py` | 最初からある（センサーのシミュレーター） |
| `aws/07-strm/02-kinesis/infra/` | 自分で作る（`CA01-STRM-002-H1`・`H2`） |
| `aws/07-strm/02-kinesis/sql/readings_clean.sql` | 自分で作る（`CA01-STRM-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1シャードは1時間約3円。作ったら、その日のうちに消す |
| かかる時間 | 作るのは2分ほど。S3に書かれるまで、バッファの長さぶん待つ |
| 作るもの | Kinesisのストリーム1つ、Firehose1つ、S3のバケット1つ、Glueの表1つ、Athenaのワークグループ1つ、IAMのロール1つ |

シミュレーターがKinesisへ送るには、boto3が要ります（`pip install boto3`）。

!!! mydiagram "今回作るアーキテクチャ"

    07章の最初のレッスンで描いた自分の構成図（`aws/07-strm/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の上の道（Kinesis・Firehose・S3・Athena）です
    - 図の Firehose の矢印に、どの時刻で分けるかを書きこもう

## 案件の場面

!!! case "AWSでも同じように受けたい"

    **代表 日向さん：** 取引のある会社がAWSを使っていて、そちらでも受けられると助かります。
    **先輩 真壁さん：** AWSなら、受け口はKinesis Data Streamsです。S3へ書くのはFirehoseに任せます。
    **小野寺さん：** Firehoseは、届いた順にファイルを作るんですよね。遅れて届いた値は、どの日のファイルに入りますか。
    **先輩 真壁さん：** そのままだと、届いた日です。値の中の`measured_at`を読ませて、測った日の場所に書かせます。

## まずイメージをつかもう

!!! analogy "例えると"

    Kinesis Data Streamsは、**番号の付いた何本かのレーン**のあるベルトコンベアです。

    - 荷物の札（パーティションキー）で、どのレーン（シャード）に乗るかが決まる。同じ札の荷物は、同じレーンを順番に流れる
    - レーンごとに、1秒に運べる量が決まっている。足りなければレーンを増やす
    - Firehoseは、レーンの終わりで荷物をまとめて箱に詰め、倉庫（S3）の棚に置く係。箱の送り状（`measured_at`）を見て、棚を選ぶ

    **例えが合わないところ：** 本物のベルトコンベアは、荷物を取ったらなくなります。Kinesisは、読んでも消えません。保存期間（24時間）のあいだは、何人でも、何回でも読めます。

```mermaid
flowchart LR
  S["センサー<br>（シミュレーター）"] -->|PutRecords<br>キー＝device_id| K["Kinesis<br>1シャード"]
  K --> F["Firehose<br>JQで dt・house を取り出す"]
  F -->|15分ごと| R[("S3<br>raw/readings/dt=…/house=…/")]
  F -.->|取り出せない値| E[("S3<br>errors/")]
  R --> A["Athena<br>パーティション射影"]
```

## 仕組みを知ろう

### 1. シャードの数を決める

1つのシャードに書けるのは、1秒に1,000件か1MBまでです。読むのは1秒に2MBまでです。

36台が10秒ごとに1件（約190バイト）なら、1秒に約3.6件・約0.7KBです。1シャードで十分です。来年、36棟（108台）にしても、1秒に約11件です。

| 方式 | 料金のかかり方 | 向いているとき |
|---|---|---|
| プロビジョンド | シャード1本1時間ごと（東京で$0.0195）＋書いた件数 | 量が読める。少なく一定 |
| オンデマンド | ストリーム1時間ごと（東京で$0.052）＋書いた量・読んだ量 | 量が読めない。急に増える |

### 2. パーティションキーと順番

`PutRecords`で送るとき、1件ごとにパーティションキーを付けます。同じキーの値は同じシャードに入り、入った順に読まれます。センサーごとの順番を保ちたいので、キーは`device_id`にします。

### 3. Firehoseの動的パーティション

Firehoseは、届いた値を溜めて、まとめてS3に書きます。置き場所（prefix）には、2種類の書き方があります。

| 書き方 | 決まるもの |
|---|---|
| `!{timestamp:yyyy-MM-dd}` | Firehoseが受け取った時刻（処理時刻） |
| `!{partitionKeyFromQuery:dt}` | 値の中から、JQで取り出した値（ここでは測った日） |

動的パーティションでは、JQで`{dt: .measured_at[0:10], house: .house_id}`のように取り出します。`measured_at`は日本時間（`+09:00`）付きなので、先頭の10文字が日本時間の日付です。

キーを取り出せない値（JSONでない、`measured_at`がない）は、`error_output_prefix`の場所に書かれます。動的パーティションでは、この設定が必須です。

### 4. バッファの長さと料金

Firehoseは、決めた大きさか時間を超えたらS3へ書きます。動的パーティションでは、パーティション（ここでは12棟）ごとにファイルができます。

| 間隔 | 1か月のファイルの数（12棟） | 動的パーティションのファイルの料金（$0.008／1,000個） |
|---|---|---|
| 60秒 | 518,400個 | 約$4.1 |
| 900秒 | 34,560個 | 約$0.28 |

暑さの知らせは04の検知役が出すので、S3は15分遅れても困りません。間隔を長くして、ファイルの数を減らします。

Firehoseの受け取る量は、1件ごとに5KB単位へ切り上げて数えます。190バイトの値も5KBとして数え、月に約47GB分です。1件が小さいときは、ここが料金の中心になります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>シャード | Kinesisのストリームの中のレーン。書ける量・読める量の単位 |
| <span class="term-star">★</span>パーティションキー | 値がどのシャードに入るかを決める文字。同じキーの値は順番が保たれる |
| <span class="term-star">★</span>動的パーティション | Firehoseが値の中身から置き場所を決める機能 |
| ☆バッファ | まとめて書くまで、値を溜めておく場所。大きさと時間で決める |

!!! question "考えてみよう　`CA01-STRM-002-Q1`"

    来年、棟が36棟に増え、さらにセンサーを1秒ごとに測るように変えたい、と言われました。

    - 1秒に何件・何KBになりますか。シャードはいくつ要りますか。
    - Firehoseの料金は、何倍になりますか。1件の大きさを変えずに、料金を抑える方法はありますか。

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/main.tf`に、家の電力の計測値を、Kinesis・Firehose・S3を通して、Athenaで調べる仕組みを書きます。Glueの表`readings`では、家の番号`H01`〜`H12`を、カンマでつないだ1つの文字列で書きます。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 数を並べて、決まった形の文字にして、つなぐ | Glueの表`readings`のパーティション射影で、`house`の値を書く |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/07-strm
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/07-strm
```

**目的：** Athenaが、`house`ごとのフォルダを探さずにすむように、取りうる値を全部書いておきます。12個を手で並べずに、1〜12の数から作ります。

設計では、`H01`から`H12`までの家の番号を、カンマでつないだ1つの文字列にします。3つの関数と、06章のfor式を組み合わせます。

| 関数 | すること |
|---|---|
| `range(始まり, 終わり)` | 始まりから、終わりの**1つ前**までの数のリスト |
| `format("H%02d", 数)` | 数を、決まった形の文字列にする。`%02d`は「2桁、足りなければ前を0で埋める」 |
| `join(",", リスト)` | リストの要素を、`,`でつないだ1つの文字列にする |

1つずつ試してから、組み合わせます。

```console
$ terraform console
> range(1, 4)
tolist([
  1,
  2,
  3,
])
> format("H%02d", 3)
"H03"
> [for i in range(1, 4) : format("H%02d", i)]
[
  "H01",
  "H02",
  "H03",
]
> join(",", [for i in range(1, 4) : format("H%02d", i)])
"H01,H02,H03"
> exit
```

設計の`range(1, 13)`は、1から12までです。

## 自分で書いてみよう　`CA01-STRM-002-H1`

**作るファイル：** `aws/07-strm/02-kinesis/infra/`の`versions.tf`・`backend.tf`・`providers.tf`・`variables.tf`・`main.tf`

<!-- design:aws/07-strm/02-kinesis/infra/main.tf -->
**受け口と置き場所**

1. `aws_kinesis_stream`：プロビジョンド・1シャード・24時間・KMSで暗号化（`alias/aws/kinesis`）。
2. S3のバケット：公開のブロック。`errors/`は30日、`athena-results/`は7日で消す。
3. Firehose（`extended_s3`）：
    - `kinesis_source_configuration`でストリームから読む
    - `prefix`は`raw/readings/dt=!{partitionKeyFromQuery:dt}/house=!{partitionKeyFromQuery:house}/`
    - `error_output_prefix`は`errors/!{firehose:error-output-type}/!{timestamp:yyyy-MM-dd}/`
    - 64MB・900秒・GZIP。動的パーティションを有効にする
    - `MetadataExtraction`（JQ-1.6）で`dt`と`house`、`AppendDelimiterToRecord`で1件ずつ改行
4. Glueの表`readings`：JSON、パーティション射影（`dt`は日付で`2026-01-01,NOW+1DAYS`、`house`はH01〜H12）。
5. Athenaのワークグループ：結果の置き場所と暗号化を強制、1回1GiBまで。
<!-- /design -->

## 自分で書いてみよう　`CA01-STRM-002-H2`

**作るファイル：** `infra/main.tf`の権限と、`aws/07-strm/02-kinesis/sql/readings_clean.sql`

<!-- design:aws/07-strm/02-kinesis/sql/readings_clean.sql -->
**権限と、重複を除くビュー**

1. Firehoseのロール：
    - 引き受けられるのは`firehose.amazonaws.com`だけ。`sts:ExternalId`を自分のアカウントIDに限る
    - このストリームを読む・このバケットの`raw/`と`errors/`に書く・ログを書く。`"*"`は使わない
2. `readings_clean.sql`：`device_id, seq, measured_at, dt`ごとに番号を振り、1番だけ残すビュー。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-STRM-002-H1
python check.py CA01-STRM-002-H2
cd aws/07-strm/02-kinesis/infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform apply -var suffix=$(openssl rand -hex 3)
cd ../../sim
python sensor_sim.py --minutes 6 --speed 0 --heat H05 --offline H09-N1 \
  --flaky H02-N3 --skew H07-N2:+90 --dup-rate 0.02 --sink kinesis --stream uitho-hinata-readings
```

`--speed 0`は、「いまから6分前まで」の値を、待たずにまとめて送ります。壊れた値も送ってみましょう。

```bash title="一般形"
aws kinesis put-record --stream-name ストリーム名 --partition-key 振り分けのキー --data '中身' [オプション]   # 1件送る
```

```bash
aws kinesis put-record --stream-name uitho-hinata-readings --partition-key bad \
  --cli-binary-format raw-in-base64-out --data 'not json'
```

### 確かめる

実際に試した結果です（確かめやすいように、バッファの間隔を60秒にして試しました）。

| 確かめたこと | 結果 |
|---|---|
| Firehoseが読んだ件数 | 1,291件（1,289件 ＋ 壊れた2件） |
| S3に書かれるまで | 送ってから約3分 |
| S3のファイル | 棟ごとに1つ、`raw/readings/dt=2026-12-23/house=H01/…gz`のように12個 |
| 壊れた2件 | `errors/metadata-extraction-failed/…`に1つのファイル。ログの理由は`Non JSON record provided`と`partitionKeys values must not be null or empty` |
| Athena：行数・重複を除いた行数 | 1,289行・1,266行（シミュレーターが送った数と同じ） |
| Athena：H09の止まったセンサー | H09-N1だけ6件、ほかは36件 |
| `dt`で絞らないクエリ | 7.65秒（射影で、約4,300の場所を順に見るため）。絞ると0.4〜0.8秒 |

バッファを900秒に変えた設定も、そのまま受け付けられました。

!!! question "考えてみよう　`CA01-STRM-002-Q2`"

    Firehoseを使わずに、Lambdaが Kinesis から読んで、1件ずつS3に書く作りも考えられます。

    - 1か月で、S3のファイルはいくつになりますか。Athenaで読むと、何が困りますか。
    - Firehoseに任せると、どの仕事を自分で書かずに済みますか。

## Claudeと答え合わせしよう

```text
CA01-STRM-002-H1
main.tf を見て、時計が1日進んだセンサーの値が、S3のどこに書かれ、Athenaで読めるかを一緒にたどってください。
```

!!! essential "ここが大事"

    - シャードの数は、1秒の件数と大きさから決める。少なく一定ならプロビジョンド
    - 順番を保ちたい単位（センサー）を、パーティションキーにする
    - 置き場所は、届いた時刻ではなく測った時刻で決める（動的パーティション）
    - 取り出せない値は、エラーの場所に分ける。流れは止めない
    - バッファの長さは、新しさとファイルの数（料金）の取り引き。知らせは別の仕組みに任せる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| S3に何も書かれない | バッファの時間を待ったか。Firehoseのロールに、ストリームを読む権限があるか |
| 全部`errors/`に入る | JQの式の項目の名前。値がJSONか |
| Athenaで0件 | `storage.location.template`と、S3の置き場所の形が同じか（`dt=…/house=…/`） |
| Athenaが遅い | `dt`で絞ったか |

## 片付け

04のレッスンで、このストリームを使います。04まで進むなら、ここでは消しません。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/07-strm/02-kinesis/infra
terraform destroy -var suffix=作ったときの値
aws kinesis list-streams; aws s3 ls | grep uitho-hinata
```

!!! next "次のレッスン"

    次は、流れてくる値から暑さを見つけて知らせます。2回届いた値を数えず、遅れて届いた値では鳴らしません。
