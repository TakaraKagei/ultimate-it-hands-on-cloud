---
id: CA01-EVNT-002
title: AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する
level: クラウド
area: イベント駆動の処理
required: true
time_min: 240
cost: ほぼ0円（試験の数百枚なら、無料枠と数円の中）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Using Lambda with Amazon SQS（Configuring）"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html"
  - title: "Handling errors for an SQS event source in Lambda（partial batch responses）"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html"
  - title: "Configuring scaling behavior for SQS event source mappings（maximum concurrency）"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-scaling.html"
  - title: "Granting permissions to publish event notification messages to a destination（S3）"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/grant-destinations-permissions-to-s3.html"
  - title: "Pillow：Image file formats（JPEG）"
    url: "https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html"
  - title: "pip install（--platform・--only-binary）"
    url: "https://pip.pypa.io/en/stable/cli/pip_install/"
---

# AWSで作る：S3・SQS・Lambda・DynamoDBで写真を処理する

## このページでできるようになること

- 画像の処理を、失敗の種類を分けて書き、まねっこ（moto）のテストで確かめられる
- S3の通知・SQS・DLQ・Lambdaを、Terraformでつなげられる
- Linux用のライブラリ（Pillow）を、Lambdaのレイヤーにまとめられる
- 本物で、集中・壊れた画像・2回の通知・DLQとアラームを試し、数字で説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/05-evnt/02-pipeline/src/handler.py` | 自分で作る（`CA01-EVNT-002-H1`） |
| `aws/05-evnt/02-pipeline/infra/` | 自分で作る（`CA01-EVNT-002-H2`） |
| `aws/05-evnt/02-pipeline/build.sh` | 自分で作る（Pillowのレイヤーを作る） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。数百枚の試験なら、Lambda・SQSは無料枠の中、S3は数円 |
| かかる時間 | `terraform apply`は約1分半、`destroy`は約2分 |
| 作るもの | S3バケット2つ、SQSのキュー2つ（本体とDLQ）、Lambda、レイヤー、DynamoDBの表、アラーム、SNSのトピック |
| 気をつけること | 試験の写真は自分で作った画像にする。だれかが写った本物の写真は使わない |

コンソールで先に試したいときは、S3のバケットの「プロパティ」→「イベント通知」で、送り先にSQSを選べます。00章で入れたClaude in Chromeに、画面を見ながら案内してもらうこともできます。

!!! mydiagram "今回作るアーキテクチャ"

    05章の最初のレッスンで描いた自分の構成図（`aws/05-evnt/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（2つのバケット・キューと DLQ・Lambda・状態の表・アラーム）です
    - 図の矢印に、何回までやり直すか、何秒待つかを書きこもう

## 案件の場面

!!! case "まず、壊れた画像で止まらないことを見せたい"

    **お客さま 野口さん：** 来週、森下に見せます。壊れた写真を混ぜても止まらないところと、位置情報が消えるところを見せたいです。
    **先輩 真壁さん：** テストで確かめてから、本物で試しましょう。「何枚を何秒で」も測ります。お祭りの夜に何分かかるかを、数字で答えられるように。

## まずイメージをつかもう

!!! analogy "例えると"

    SQSとLambdaの組み合わせは、**伝票の箱と、伝票を取りに来る係**です。

    - 係（Lambda）は、箱から伝票を最大10枚まとめて取る
    - 処理できた伝票は捨てる。できなかった伝票だけ「やり直し」と書いて箱に戻す（`batchItemFailures`）
    - 5回戻ってきた伝票は、保留の箱（DLQ）に移る。保留の箱に入ったら、ベルが鳴る（アラーム）

    **例えが合わないところ：** 本物の伝票は、取った人の手元にあります。SQSでは、取ったメッセージは消えずに「見えなく」なるだけです。決めた時間（可視性タイムアウト）までに消さないと、また箱に見えるようになります。

```mermaid
sequenceDiagram
  participant App as アプリ
  participant Up as S3（原本）
  participant Q as SQS
  participant L as Lambda
  participant Pub as S3（公開）
  participant T as DynamoDB
  App->>Up: uploads/<id>.jpg
  Up->>Q: ObjectCreated（少なくとも1回）
  L->>Q: 最大10件を受け取る
  L->>Up: GetObject
  L->>Pub: thumb/<id>.jpg・display/<id>.jpg（Exif なし）
  L->>T: photo_id がなければ done
  L-->>Q: 失敗したものだけを返す
```

## 仕組みを知ろう

### 1. 失敗を2つに分けるコード

`process`の中で、何度やっても同じ結果になる失敗を`Permanent`という例外にまとめます。

| できごと | どうするか |
|---|---|
| 画像として読めない、対応していない形式、20MBより大きい | 状態を`failed`にして理由を残し、メッセージは終わり |
| キーが`uploads/<32桁のID>.jpg`の形でない | 何もしないで終わり |
| 処理の前に原本が消された | 何もしないで終わり |
| S3やDynamoDBの失敗など、それ以外の例外 | `batchItemFailures`にメッセージのIDを入れて返す |

解凍すると巨大になる画像（解凍爆弾）は、`Image.MAX_IMAGE_PIXELS`を決めておくとエラーになります。これも`Permanent`です。

### 2. Exifを捨てる前に、読む・回す

スマホの写真は、向きをExifの「Orientation」に持っていることがあります。Exifを捨てるだけだと、画像が横に倒れたままです。そこで、次の順で処理します。

1. 撮影日時（`DateTimeOriginal`）を読んで、状態の表に残す
2. `ImageOps.exif_transpose`で、向きを画像そのものに反映する
3. 保存するときに`exif=`を渡さない。PillowのJPEGの保存は、渡さなければExifを付けない

### 3. Linux用のPillowをレイヤーにする

Pillowは、中にC言語で書かれた部分があります。Macで`pip install`したものは、LambdaのLinuxでは動きません。`build.sh`で、Linux（aarch64）用の完成品（wheel）を取ってきます。

```bash
pip install --target build/layer/python \
  --platform manylinux_2_28_aarch64 --implementation cp --python-version 3.13 \
  --only-binary=:all: pillow==13.0.0
```

Pillow 13のwheelは、`manylinux_2_28`（glibc 2.28以上）向けです。古い`manylinux2014`を指定すると、「No matching distribution」で見つかりません。Lambdaの`python3.13`はAmazon Linux 2023の上で動くので、`manylinux_2_28`で動きます。

### 4. Terraformのつなぎ方

| ファイル | 中身 |
|---|---|
| `storage.tf` | 原本と公開のバケット、公開の禁止、原本を7日で消すライフサイクル、状態の表 |
| `queue.tf` | 本体のキューとDLQ（`maxReceiveCount = 5`）、S3からだけ送れるキューのポリシー、通知、アラーム |
| `lambda.tf` | レイヤー、関数（arm64・1GB・60秒）、最小の権限、イベントソース（10件ずつ・`ReportBatchItemFailures`・最大同時実行5） |

S3の通知を作る前に、キューのポリシーができていないと、作成に失敗します。`depends_on`で順番を決めます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>イベントソースマッピング | LambdaがSQSなどからメッセージを取りに行く設定。まとめる数や同時に動く数を決める |
| <span class="term-star">★</span>部分的なバッチの応答 | まとめて受け取ったうち、失敗したものだけを返す仕組み（`ReportBatchItemFailures`） |
| ☆レイヤー | 関数のコードとは別に、ライブラリをまとめて載せる仕組み |
| ☆wheel | Pythonのパッケージの完成品。OSとCPUごとに作られることがある |

!!! question "考えてみよう　`CA01-EVNT-002-Q1`"

    `handler`は、1つのメッセージで失敗しても、例外を外に投げず、`batchItemFailures`に入れて次へ進みます。

    - もし例外を外に投げたら、同じまとまりのほかの9枚はどうなりますか。
    - `ReportBatchItemFailures`を設定し忘れたまま`batchItemFailures`を返すと、何が起きますか。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`src/handler.py`に、S3に写真が置かれたら、小さい画像と表示用の画像を作るLambdaの関数を書きます。

- `render`：画像を開いて撮影日時を読み、向きを直して、320ピクセルと1280ピクセルの画像を、Exif（位置などの情報）なしで作る
- `record`：処理した結果を、DynamoDBに1回だけ書く
- `process`：原本を読み、`render`した画像を公開用のバケットに書き、`record`する
- `handler`：キューから届いたメッセージを1つずつ`process`し、失敗したものだけを返す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 画像を、バイト列のまま扱う | `render`で、S3から読んだバイト列を画像として開く |
| 2 | 開いて、撮影日時を読む | `render`で、形式を確かめ、撮影日時を読む |
| 3 | 小さくして、Exifを付けずに保存する | `render`で、2つの大きさの画像を作る |
| 4 | S3を読み書きする | `process`で、原本を読み、作った画像を書く |
| 5 | DynamoDBを、ふつうの値で読み書きする | `record`で、1回だけ書く |
| 6 | エラーの詳しい情報をログに出す | `process`と`handler`で、失敗をログに出す |

書く前に、画像の扱いと、S3の読み書きを、手元で小さく試します。S3は、04章と同じく**moto**（AWSのまね）を使うので、クラウドには何も作りません。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 画像を、バイト列のまま扱う

**目的：** `render`が受け取るのは、S3から読んだ画像のバイト列です。ファイルへ保存せずに、そのまま画像として開く方法を試します。

**Pillow**（`PIL`）は、画像を読み書きするライブラリです。クラウドのストレージから読んだ画像は、ファイルではなく**バイト列**（`bytes`）です。`io.BytesIO(バイト列)`は、バイト列を「ファイルのように読み書きできるもの」にします。`Image.open`に渡すと、ファイルを開いたように読めます。

練習用に、撮影日時のExif（写真に付く情報）を入れた、4000×3000の画像を作ります。`Image.new`は、1色の新しい画像を作ります。

```python title="一般形"
画像 = Image.new("RGB", (幅, 高さ), 色)   # 1色の新しい画像
exif = Image.Exif()                       # 空の Exif（写真に付く情報）
exif.get_ifd(まとまりの番号)[番号] = 値    # Exif の、まとまりの中の番号に値を入れる
画像.save(保存先, "形式", exif=exif)       # 画像を保存する（形式は "JPEG" など）
```

```pycon
>>> import io
>>> from PIL import Image
>>> img = Image.new("RGB", (4000, 3000), "skyblue")
>>> exif = Image.Exif()
>>> exif.get_ifd(0x8769)[36867] = "2026:05:03 10:15:00"
>>> buf = io.BytesIO()
>>> img.save(buf, "JPEG", exif=exif)
>>> data = buf.getvalue()
>>> type(data).__name__
'bytes'
```

`buf.getvalue()`で、書きこんだ中身をバイト列として取り出します。

### 2. 開いて、撮影日時を読む

**目的：** `render`は、JPEGとPNG以外を断り、撮影日時を結果に記録します。画像の形式と大きさ、撮影日時の読み方を試します。

`.format`は画像の形式、`.size`は（幅, 高さ）です。撮影日時は、Exifの中の`0x8769`（撮影の情報のまとまり）の、`36867`番（DateTimeOriginal）にあります。`datetime.datetime.strptime(文字列, 形)`は、決まった形の文字列を、日時にします（`%Y`は年、`%m`は月、`%d`は日、`%H:%M:%S`は時刻）。

```python title="一般形"
画像.getexif().get_ifd(まとまりの番号).get(番号)   # 画像の Exif から、値を1つ読む（なければ None）
```

```pycon
>>> photo = Image.open(io.BytesIO(data))
>>> photo.format
'JPEG'
>>> photo.size
(4000, 3000)
>>> raw = photo.getexif().get_ifd(0x8769).get(36867)
>>> raw
'2026:05:03 10:15:00'
>>> import datetime
>>> datetime.datetime.strptime(raw, "%Y:%m:%d %H:%M:%S").isoformat()
'2026-05-03T10:15:00'
```

### 3. 小さくして、Exifを付けずに保存する

**目的：** 表示用の画像に、撮った場所などのExifを残すと、見た人に知られてしまいます。`render`は、元の画像を残したまま小さい画像を作り、Exifを付けずに保存します。

`.convert("RGB")`は、色の形をRGBにそろえます（PNGの透明などを外して、JPEGで保存できるようにする）。`.copy()`は、画像の複製です。`.thumbnail((幅, 高さ))`は、縦横の比を保ったまま、その大きさに収まるように**その画像自体を**小さくします（新しい画像は返しません）。そのため、元の画像を残したいときは、`.copy()`してから小さくします。

```python title="一般形"
画像.convert("RGB")           # 色の形を RGB にそろえた、新しい画像
画像.copy()                   # 画像の複製
画像.thumbnail((幅, 高さ))    # 縦横の比を保って、その大きさに収まるまで小さくする（その画像自体が変わる）
```

```pycon
>>> small = photo.convert("RGB").copy()
>>> small.thumbnail((320, 320))
>>> small.size
(320, 240)
>>> photo.size
(4000, 3000)
>>> out = io.BytesIO()
>>> small.save(out, "JPEG", quality=85)
>>> Image.open(io.BytesIO(out.getvalue())).getexif().get_ifd(0x8769).get(36867) is None
True
```

`save`に`exif=`を渡さなかったので、保存した画像には、撮影日時（位置などの個人の情報も）が付いていません。

### 4. S3を読み書きする

**目的：** `process`は、原本のバケットから画像を読み、作った画像を公開用のバケットに書きます。AWSに何も作らずに試せるように、04章と同じmotoを使います。

`boto3.client("s3")`のおもな呼び出しです。`put_object`で書き、`head_object`で中身を読まずに大きさなどを確かめ、`get_object`で読みます。`get_object`の返事の`"Body"`は、`.read()`でバイト列になります。

```python title="一般形"
s3 = boto3.client("s3")
s3.create_bucket(Bucket="バケット名", CreateBucketConfiguration={"LocationConstraint": "リージョン"})
s3.put_object(Bucket="バケット名", Key="キー", Body=バイト列, ContentType="形式")   # 書く
s3.head_object(Bucket="バケット名", Key="キー")                                   # 中身を読まずに、大きさなどを見る
s3.get_object(Bucket="バケット名", Key="キー")["Body"].read()                      # 読む
```

```pycon
>>> from moto import mock_aws
>>> mock = mock_aws()
>>> mock.start()
>>> import boto3
>>> s3 = boto3.client("s3", region_name="ap-northeast-1")
>>> r = s3.create_bucket(Bucket="uitho-photo-raw", CreateBucketConfiguration={"LocationConstraint": "ap-northeast-1"})
>>> r = s3.put_object(Bucket="uitho-photo-raw", Key="uploads/a1.jpg", Body=b"hello", ContentType="image/jpeg")
>>> head = s3.head_object(Bucket="uitho-photo-raw", Key="uploads/a1.jpg")
>>> head["ContentLength"]
5
>>> s3.get_object(Bucket="uitho-photo-raw", Key="uploads/a1.jpg")["Body"].read()
b'hello'
```

ないものを`head_object`すると、`ClientError`の`Code`が`"404"`になります（`get_object`では`"NoSuchKey"`）。

```pycon
>>> from botocore.exceptions import ClientError
>>> try:
...     s3.head_object(Bucket="uitho-photo-raw", Key="uploads/none.jpg")
... except ClientError as e:
...     print(e.response["Error"]["Code"])
...
404
```

### 5. DynamoDBを、ふつうの値で読み書きする

**目的：** 同じ写真のメッセージが2回届いても、結果を2回書かないようにします。`record`は、ふつうのPythonの値のまま、「まだないときだけ」書きます。

04章の`boto3.client("dynamodb")`は、値を`{"S": …}`の形で書きました。`boto3.resource("dynamodb").Table("表の名前")`を使うと、ふつうのPythonの値のまま読み書きできます。`put_item`の`ConditionExpression`と、失敗したときの`ClientError`は、04章と同じです。

```pycon
>>> ddb = boto3.client("dynamodb", region_name="ap-northeast-1")
>>> r = ddb.create_table(TableName="state", KeySchema=[{"AttributeName": "photo_id", "KeyType": "HASH"}], AttributeDefinitions=[{"AttributeName": "photo_id", "AttributeType": "S"}], BillingMode="PAY_PER_REQUEST")
>>> table = boto3.resource("dynamodb", region_name="ap-northeast-1").Table("state")
>>> r = table.put_item(Item={"photo_id": "a1", "status": "done"})
>>> table.get_item(Key={"photo_id": "a1"})["Item"]
{'photo_id': 'a1', 'status': 'done'}
>>> ddb.get_item(TableName="state", Key={"photo_id": {"S": "a1"}})["Item"]
{'photo_id': {'S': 'a1'}, 'status': {'S': 'done'}}
>>> mock.stop()
```

同じ項目を、`Table`はふつうの辞書で、`client`は`{"S": …}`の形で返しました。

### 6. エラーの詳しい情報をログに出す

**目的：** 思っていなかったエラーと、壊れた画像のような分かっている失敗を、ログで区別できるようにします。

`logging`の`log.exception("メッセージ")`は、`except`の中で使うと、メッセージと一緒に、エラーの詳しい情報（どこで起きたか。トレースバック）もログに出します。`log.warning`は、メッセージだけです。思っていなかったエラーは`log.exception`で、理由の分かっている失敗（壊れた画像など）は`log.warning`で出すと、ログを読む人が区別できます。

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CA01-EVNT-002-H1`

**作るファイル：** `aws/05-evnt/02-pipeline/src/handler.py`

<!-- design:aws/05-evnt/02-pipeline/src/handler.py -->
**`handler.py`の設計**

1. 環境変数`PUBLIC_BUCKET`・`STATE_TABLE`。キーの形`uploads/<32桁の16進>.jpg|jpeg|png`。`Image.MAX_IMAGE_PIXELS`。
2. `render(data)`：
    - 開けなければ`Permanent`。形式がJPEG・PNGでなければ`Permanent`
    - 撮影日時を読み、`exif_transpose`で回し、RGBにする
    - `thumb`（320）と`display`（1280）を、Exifなしで保存する
3. `record(photo_id, status, **fields)`：`attribute_not_exists(photo_id)`で書く。条件が外れたら`False`。
4. `process(bucket, key)`：
    - 形の違うキー、消えた原本は終わり
    - `Permanent`なら`failed`を書いて`"failed"`
    - 出力を`{size}/{photo_id}.jpg`に書き、`record`の結果で`"done"`か`"duplicate"`
5. `handler(event, context)`：
    - `s3:TestEvent`は飛ばす。キーは`unquote_plus`で戻す
    - 例外が出たメッセージのIDだけを`batchItemFailures`に入れて返す
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-EVNT-002-H1
```

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、写真を処理する仕組み（バケット・キュー・Lambda）を作ります。`lambda.tf`では、Pillowを入れたzipを、Lambdaのレイヤー（関数とは別に置くライブラリ）にします。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | ファイルの中身から指紋を作る（`filebase64sha256`） | `lambda.tf`で、レイヤーのzipが変わったときだけ新しい版を作る |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/05-evnt
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/05-evnt
```

**目的：** レイヤーのzipの名前が同じままだと、Terraformは中身が変わったことに気づけません。`lambda.tf`は、zipの中身から作った指紋を渡して、中身が変わったときだけ新しい版を作らせます。

`filebase64sha256(パス)`は、ファイルの中身から、指紋（SHA-256のハッシュ）を作る関数です。中身が1文字でも変わると、別の値になります。Lambdaのレイヤーの`source_code_hash`にこれを入れると、zipの中身が変わったときだけ、Terraformが新しい版を作ります（名前が同じでも、中身の変化に気づけます）。

`app.py`を作って、次の1行を書きます。

```text title="aws/try/05-evnt/app.py"
print("v1")
```

```console
$ terraform console
> filebase64sha256("${path.module}/app.py")
"4qglVn7fYBcxbxNRKzXr15VFlFEGXxHtx97QX2vIqQ8="
> exit
```

`app.py`を書きかえてから、もう一度試すと、値が変わります。

## 自分で書いてみよう　`CA01-EVNT-002-H2`

**作るファイル：** `aws/05-evnt/02-pipeline/infra/`（`storage.tf`・`queue.tf`・`lambda.tf`・`variables.tf`ほか）

<!-- design:aws/05-evnt/02-pipeline/infra/queue.tf -->
**`infra/`の設計**

1. `variables.tf`：`name`・`suffix`・`lambda_timeout`（60）・`max_concurrency`（5）・`upload_retention_days`（7）。
2. `storage.tf`：
    - バケット2つと、両方の公開の禁止
    - 原本の`uploads/`を消すライフサイクルと、状態の表（`photo_id`）
3. `queue.tf`：
    - DLQと、本体のキュー（可視性タイムアウト`var.lambda_timeout * 6`、`maxReceiveCount = 5`）
    - キューのポリシー（`s3.amazonaws.com`・`aws:SourceArn`・`aws:SourceAccount`）
    - 通知（`uploads/`）とDLQのアラーム、SNSのトピック
4. `lambda.tf`：
    - レイヤー、ロググループ、最小の権限（読むのは`uploads/*`、書くのは`thumb/*`・`display/*`）
    - 関数と、イベントソースマッピング（`ReportBatchItemFailures`・`maximum_concurrency`）
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-EVNT-002-H2
cd aws/05-evnt/02-pipeline
bash build.sh
cd infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform apply -var suffix=$(openssl rand -hex 3)
```

### 確かめる

実際に動かした結果です。

**動作の確認**

12MP（4000×3000、9.3MB）の、撮影日時・位置・向き（90度）の入ったJPEGを上げました。

| 試したこと | 結果 |
|---|---|
| 写真を上げる | `done`。撮影日時が残った。1枚の処理は1.46秒、メモリは260MB |
| 出力のExif | サムネイル240×320、表示用960×1280（向きが反映されて縦長）。Exifは0件、位置情報なし |
| 壊れたJPEG | `failed`（画像として読めない：OSError）。やり直しはなし |
| PNG（透明あり） | `done`。RGBにしてJPEGで保存 |
| 形の違うキー | `skip`。何もしない |
| 同じキーに上げ直す | 2回目の通知で`duplicate`。出力は上書きで、2つのまま |

最初の1件は、通知を設定したときの`s3:TestEvent`でした。初回の起動（Init）に732ミリ秒かかっています。

**集中したとき**

サーバーの中でのコピー（`copy_object`）で、300枚を1.1秒で上げました。手元の回線の速さに左右されないためです。

| 設定 | 300枚が終わるまで | 半分が終わるまで |
|---|---|---|
| 10件ずつ・最大同時実行5（3回） | 89秒・81秒・85秒 | 38〜44秒 |
| 1件ずつ・最大同時実行5 | 81秒 | 40秒 |
| 1件ずつ・最大同時実行10 | **37秒** | 22秒 |

まとめる数を変えても、ほとんど変わりませんでした。1枚に約1.2秒かかる計算の処理なので、速さは「同時に動く数」で決まります。同時実行10で毎秒約8.1枚です。001の見積もり（10 ÷ 1.2 ＝ 8.33枚/秒）と、ほぼ同じでした。アカウントの上限（10）いっぱいでも、Lambdaの絞り（Throttles）は0でした。

**DLQとアラーム**

JSONでない本文のメッセージを、キューに直接送りました。毎回`batchItemFailures`で返され、やり直されます。

| 経過 | できごと |
|---|---|
| 0秒 | 1回目の失敗 |
| 約6分 | 2回目（可視性タイムアウトの360秒の後） |
| 約11分 | 5回失敗して、DLQへ |
| 約14分 | アラームが`ALARM`に |

この試験では、途中で可視性タイムアウトを60秒に縮めています。360秒のままなら、DLQに入るまで約30分かかります（5回 × 6分）。

!!! question "考えてみよう　`CA01-EVNT-002-Q2`"

    R4は「15分以内に、運用の担当者が気づける」です。

    - 可視性タイムアウト360秒・`maxReceiveCount = 5`のままでは、DLQのアラームはR4に間に合いません。どうしますか。
    - 可視性タイムアウトを短くする以外の方法も考えてください。それぞれ、何と引き換えになりますか。

## Claudeと答え合わせしよう

```text
CA01-EVNT-002-H1
handler.py で、1枚の失敗がほかの写真に影響するところや、2回目の通知でフィードに二重に出るところがないか確かめてください。
```

!!! essential "ここが大事"

    - 失敗を分け、ずっと失敗するものは記録して終わり。一時的な失敗だけをやり直す
    - 失敗したメッセージだけを返す（`ReportBatchItemFailures`）。設定を忘れると、まとめてやり直しになる
    - 計算に時間がかかる処理の速さは、同時に動く数で決まる。見積もりと測定を突き合わせる
    - 「何分で気づけるか」は、可視性タイムアウトと回数のかけ算で決まる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `No matching distribution found for pillow` | `--platform`がwheelの対応と合っているか（Pillow 13は`manylinux_2_28_aarch64`） |
| `Unable to import module 'handler': No module named 'PIL'` | レイヤーのzipの中が`python/PIL/...`になっているか |
| 通知の作成で`Unable to validate the following destination configurations` | キューのポリシーが先にできているか（`depends_on`） |
| 何も処理されない | 通知の`filter_prefix`と、上げたキーが合っているか |
| 出力の画像が横に倒れている | Exifを捨てる前に`exif_transpose`したか |

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/05-evnt/02-pipeline/infra
terraform destroy -var suffix=<applyのときと同じ文字>
```

バケットは`force_destroy = true`なので、中の画像ごと消えます。消えたかは、`aws s3 ls`・`aws sqs list-queues --queue-name-prefix uitho`・`aws lambda list-layers`で確かめます。

!!! next "次のレッスン"

    次のレッスンでは、複数の手順（写真の検査・変換・通知）をStep Functionsでつなぎ、途中で失敗したときのやり直しと補償を設計します。
