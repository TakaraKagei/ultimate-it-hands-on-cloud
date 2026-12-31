---
id: CG01-EVNT-002
title: Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run
level: クラウド
area: イベント駆動の処理
required: true
time_min: 240
cost: ほぼ0円（試験の数百枚なら、無料枠と数円の中）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Create a trigger for Cloud Storage events（Eventarc）"
    url: "https://cloud.google.com/eventarc/docs/run/create-trigger-storage-gcloud"
  - title: "Dead-letter topics（Pub/Sub）"
    url: "https://cloud.google.com/pubsub/docs/handling-failures"
  - title: "Troubleshoot Cloud Run issues（request aborted）"
    url: "https://cloud.google.com/run/docs/troubleshooting#abort-request"
  - title: "Set maximum concurrent requests per instance（Cloud Run）"
    url: "https://cloud.google.com/run/docs/about-concurrency"
  - title: "Pub/Sub pricing"
    url: "https://cloud.google.com/pubsub/pricing"
---

# Google Cloudで作る：Cloud Storage・Eventarc・Pub/Sub・Cloud Run

## このページでできるようになること

- 「押し込む（push）」と「取りに行く（pull）」の違いが、集中したときの動きをどう変えるか説明できる
- Eventarcのトリガーに、デッドレターとやり直しの間隔を設定できる
- 処理用とトリガー用で、サービスアカウントの権限を分けられる
- 300枚を一度に上げる試験で、pushの弱点を数字で確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/05-evnt/02-pipeline/src/main.py`・`requirements.txt` | 自分で作る（`CG01-EVNT-002-H1`） |
| `gcp/05-evnt/02-pipeline/deploy.sh`・`cleanup.sh` | 自分で作る（`CG01-EVNT-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。Pub/Subは月10GiBまで無料。Cloud Runは無料枠の中、Cloud Storageは数円 |
| かかる時間 | `deploy.sh`は約2分。はじめてEventarcを使うときは、権限が行き渡るまで数分待つことがある |
| 作るもの | バケット2つ、サービスアカウント2つ、Cloud Runのサービス、Eventarcのトリガー、Pub/Subのトピックとサブスクリプション |
| 気をつけること | `--source`でのデプロイは、Artifact Registryとバケットを自動で作る。片付けで消す |

```bash
gcloud services enable eventarc.googleapis.com pubsub.googleapis.com run.googleapis.com \
  cloudbuild.googleapis.com artifactregistry.googleapis.com
```

!!! mydiagram "今回作るアーキテクチャ"

    05章の最初のレッスンで描いた自分の構成図（`gcp/05-evnt/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（2つのバケット・Eventarc・Cloud Run・Firestore・デッドレター）です
    - 図の矢印に、何回までやり直すか、何秒待つかを書きこもう

## 案件の場面

!!! case "設計どおりに、本物で確かめる"

    **お客さま 森下さん：** 設計はわかりました。お祭りの夜みたいに、一度にたくさん上がっても大丈夫ですか。
    **先輩 真壁さん：** 作って、300枚を一度に上げて確かめます。この仕組みは、イベントを「届けに来る」作りです。集中したときに何が起きるかを、数字で見ましょう。

## まずイメージをつかもう

!!! analogy "例えると"

    キューから**係が伝票の箱に取りに行く**やり方を、pullと呼びます。今回の作りは、**配達員が係の窓口まで伝票を届けに来る**やり方（push）です。

    - 窓口が全部ふさがっていると、配達員は「受け取れません」と言われて持ち帰る（429・500）
    - 配達員は、少し待ってからまた届けに来る（やり直しの間隔）
    - 5回届けて受け取ってもらえなければ、保留の箱（デッドレターのトピック）に入れる

    **例えが合わないところ：** 本物の配達員は、窓口が空くのを待っていてくれることもあります。Cloud Runは少しだけ待ちますが、長く待つと「受け取れません」を返します。

```mermaid
flowchart LR
  Up[("原本のバケット")] -->|"finalized"| EA["Eventarc<br>（Pub/Sub）"]
  EA -->|"push（HTTP）"| R["Cloud Run<br>1インスタンス1件・最大10"]
  R -->|"2xx：終わり"| EA
  R -.->|"429・500：やり直し<br>10〜60秒あけて"| EA
  EA -->|"5回届かない"| D["デッドレターのトピック"]
  R --> Pub[("公開のバケット")]
  R --> FS[("Firestore<br>photos/{id}")]
```

## 仕組みを知ろう

### 1. 返す状態コードが、やり直しの合図

Cloud Runのサービスが2xxを返すと、イベントは終わりです。それ以外を返すと、Pub/Subがやり直します。そこで、コードは次のように書きます。

| できごと | どうするか |
|---|---|
| 壊れた画像・大きすぎる原本 | Firestoreに`failed`を記録し、正常に終える（2xx） |
| 2回目のイベント | Firestoreの`create`が`AlreadyExists`になる。`duplicate`として正常に終える |
| 書き込みの失敗など | 例外を外に出す（500）。Pub/Subがやり直す |

つまり、HTTPの状態コードが「やり直すかどうか」の合図です。

### 2. 1インスタンスに1件ずつ

Cloud Runは、1つのインスタンスで複数のリクエストを同時に受けられます（既定は80）。画像の処理は1件で1つのCPUを使い切るので、`--concurrency 1`にします。同時に何件も受けると、1件ずつが遅くなり、タイムアウトが増えます。

### 3. サービスアカウントを2つに分ける

| サービスアカウント | 役割 | 付ける権限 |
|---|---|---|
| `uitho-photo-run` | 処理のサービスが使う | 原本を読む（`objectViewer`）、出力を書く（`objectUser`）、Firestore（`datastore.user`） |
| `uitho-photo-trigger` | Eventarcが、サービスを呼ぶときに使う | `run.invoker`（このサービスだけ）、`eventarc.eventReceiver` |

出力を同じキーで上書きするには、削除の権限も要ります。`objectCreator`では2回目の書き込みが失敗するので、`objectUser`にします。

### 4. 2つのサービスエージェント

Google Cloudのサービスは、裏で動く専用のアカウント（サービスエージェント）を持っています。

| エージェント | 要る権限 | 理由 |
|---|---|---|
| Cloud Storageのエージェント | プロジェクトの`pubsub.publisher` | バケットのできごとを、Pub/Subに出す |
| Pub/Subのエージェント（`gcp-sa-pubsub`） | デッドレターのトピックの`publisher`、元のサブスクリプションの`subscriber` | 届かなかったメッセージを、デッドレターに移す |

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>Eventarc | Googleのサービスのできごとを、Cloud Runなどに届ける仕組み。中ではPub/Subを使う |
| <span class="term-star">★</span>push・pull | メッセージを、受け手に送り込むか（push）、受け手が取りに行くか（pull） |
| ☆サービスエージェント | Google Cloudのサービスが、裏で使う専用のアカウント |
| ☆デッドレターのトピック | 決めた回数届けても受け取られなかったメッセージを、移しておくトピック |

!!! question "考えてみよう　`CG01-EVNT-002-Q1`"

    この作りでは、壊れた画像のときに、正常に終える（2xx）ことでやり直しを止めます。

    - 壊れた画像のときに例外を出してしまうと、何が起きますか。費用と、ほかの写真への影響を考えてください。
    - 逆に、一時的な失敗まで正常に終えてしまうと、何が起きますか。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`src/main.py`に、Cloud Storageに写真が置かれたら、小さい画像と表示用の画像を作る関数を書きます。

- `render`・`taken_at`：画像を開いて撮影日時を読み、向きを直して、320ピクセルと1280ピクセルの画像を、Exif（位置などの情報）なしで作る
- `record`：処理した結果を、Firestoreに1回だけ書く
- `process`：原本を読み、`render`した画像を公開用のバケットに書き、`record`する

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 画像を、バイト列のまま扱う | `render`で、Cloud Storageから読んだバイト列を画像として開く |
| 2 | 開いて、撮影日時を読む | `render`で形式を確かめ、`taken_at`で撮影日時を読む |
| 3 | 小さくして、Exifを付けずに保存する | `render`で、2つの大きさの画像を作る |
| 4 | Cloud Storageを読み書きする | `process`で、原本を読み、作った画像を書く |

書く前に、画像の扱いと、Cloud Storageの読み書きを確かめます。画像の扱いは、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 画像を、バイト列のまま扱う

**目的：** `render`が受け取るのは、Cloud Storageから読んだ画像のバイト列です。ファイルへ保存せずに、そのまま画像として開く方法を試します。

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

**目的：** `render`は、JPEGとPNG以外を断り、`taken_at`は撮影日時を読みます。画像の形式と大きさ、撮影日時の読み方を試します。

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

### 4. Cloud Storageを読み書きする

**目的：** `process`は、原本のバケットから画像を読み、作った画像を公開用のバケットに書きます。そのための呼び出しを、表で見ておきます。

`storage.Client()`で、Cloud Storageのクライアントを作ります。`gcs.bucket("バケット").blob("名前")`で、オブジェクトの**場所**を作ります（04章のFirestoreと同じく、場所を作るだけでは通信しません）。このライブラリ（`google-cloud-storage`）は、関数の`requirements.txt`に書いて、Cloud Runの側で入れます。手元の仮想環境には入っていないので、表で確かめます。

おもな操作は、次のとおりです。

| 書き方 | すること |
|---|---|
| `blob.download_as_bytes()` | 中身を、バイト列で読む。ないときは`google.api_core.exceptions.NotFound` |
| `blob.cache_control = "…"` | 書くときに付ける、キャッシュの指示（`upload`の前に設定する） |
| `blob.upload_from_string(バイト列, content_type="image/jpeg")` | 中身を書く（同じ名前なら上書き） |

Firestoreの`場所.create(辞書)`は、04章のとおり、すでにあると`AlreadyExists`で失敗します。`firestore.SERVER_TIMESTAMP`は、「書いたときの、サーバーの時刻を入れる」という印です。

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CG01-EVNT-002-H1`

**作るファイル：** `gcp/05-evnt/02-pipeline/src/main.py`と`requirements.txt`

<!-- design:gcp/05-evnt/02-pipeline/src/main.py -->
**`main.py`の設計**

1. 読み込み時に1回だけ：`gcs = storage.Client()`・`db = firestore.Client()`。書き出し先のバケット名は、環境変数から読んで`PUBLIC_BUCKET`に置く。`Image.MAX_IMAGE_PIXELS`
    - 動作確認は、`gcs`・`db`・`PUBLIC_BUCKET`を練習用の偽物に差しかえて試す
2. `render(data)`と`taken_at(img)`：
    - 開けなければ`Permanent`。形式がJPEG・PNGでなければ`Permanent`
    - 撮影日時を読み、`exif_transpose`で回し、RGBにする
    - `thumb`（320）と`display`（1280）を、Exifなしで保存する
3. `record(photo_id, status, **fields)`：`photos/{photo_id}`を`create`する。`AlreadyExists`なら`False`。
4. `process(bucket, name, size)`：
    - キーの形が違えば終わり。`size`が20MBを超えたら`Permanent`
    - 原本がなければ（`NotFound`）終わり
    - `Permanent`なら`failed`を記録して終わり
    - `thumb/`・`display/`に書き、`record`で`done`か`duplicate`
5. `@functions_framework.cloud_event def resize(cloud_event)`：`data`の`bucket`・`name`・`size`で`process`を呼ぶ。例外は外に出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-EVNT-002-H1
```

## 自分で書いてみよう　`CG01-EVNT-002-H2`

**作るファイル：** `gcp/05-evnt/02-pipeline/deploy.sh`と`cleanup.sh`

<!-- design:gcp/05-evnt/02-pipeline/deploy.sh -->
**`deploy.sh`の設計**

1. `set -euo pipefail`。`PROJECT_ID`と`SUFFIX`を受け取る。何度動かしても同じ結果になるように、あるものは作らない。
2. バケット2つ（`--uniform-bucket-level-access`・`--public-access-prevention`）。原本は`uploads/`を7日で消す。
3. サービスアカウント2つと、上の表の権限。
4. Cloud Storageのエージェントに`pubsub.publisher`（`gcloud storage service-agent`の出力の空白を取り除く）。
5. `gcloud run deploy --source src --function resize --base-image python313`：
    - `--set-env-vars`で`PUBLIC_BUCKET`を渡す
    - `--concurrency 1`・`--max-instances 10`・`--timeout 60`
    - `--no-allow-unauthenticated`と、トリガー用に`run.invoker`
6. `gcloud eventarc triggers create`（`type=google.cloud.storage.object.v1.finalized`・`bucket=...`）。
7. デッドレター：
    - トピックと、溜めておくサブスクリプション。Pub/Subのエージェントの権限
    - トリガーのサブスクリプションに`--dead-letter-topic`と`--max-delivery-attempts 5`
    - やり直しの間隔（`--min-retry-delay 10s`・`--max-retry-delay 60s`）
8. `cleanup.sh`：作ったものと、`--source`のデプロイが自動で作ったものを消す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-EVNT-002-H2
cd gcp/05-evnt/02-pipeline
PROJECT_ID=自分のプロジェクトID SUFFIX=$(openssl rand -hex 3) bash deploy.sh
```

### 確かめる

実際に動かした結果です。

**つまずき1：「サービスアカウントが存在しない」**

Cloud Storageのエージェントに権限を付けるところで、何度やっても失敗しました。

```text
ERROR: (gcloud.projects.add-iam-policy-binding) INVALID_ARGUMENT: Service account
  service-NNNN@gs-project-accounts.iam.gserviceaccount.com does not exist.
```

はじめは「できたばかりで、まだ行き渡っていない」と考え、8分待ってやり直しました。それでも同じでした。原因は、`gcloud storage service-agent`の出力の**先頭に付いた空白**でした。`serviceAccount:  service-...`という、存在しない名前を渡していたのです。`tr -d '[:space:]'`で取り除くと、すぐに通りました。

エラーの文面を信じる前に、渡している値そのものを確かめます。

**つまずき2：Eventarcの権限が行き渡っていない**

APIを有効にした直後は、トリガーの作成が「Eventarc Service Agent」の権限の不足で失敗しました。2分待ってもう一度動かすと、作れました。`deploy.sh`は何度動かしても同じ結果になるので、そのままやり直せます。

**動作の確認**

| 試したこと | 結果 |
|---|---|
| 12MPの写真（撮影日時・位置・向き付き） | `done`。上げてから3.5秒。サムネイル240×320、表示用960×1280、Exifは0件 |
| 壊れたJPEG | `failed`。やり直しはなし |
| PNG | `done` |
| 同じキーに上げ直す | `duplicate`。出力は2つのまま |

**集中したとき**（300枚を0.8秒でコピー、最大10インスタンス・1件ずつ）

| 項目 | 結果 |
|---|---|
| 300枚が終わるまで | 59秒 |
| 半分が終わるまで | 29秒 |
| 受け取れずに戻したリクエスト | **178件**（500が154件、429が24件） |
| デッドレターに入った写真 | 0 |

1枚1.2秒ほどで、10インスタンスなら、計算では約36秒で終わるはずです。

インスタンスがふさがっている間に届いたリクエストが、次のエラーで戻されました。

```text
The request was aborted after waiting too long for an available instance.
```

戻されたイベントは、10秒以上あけてやり直されます。そのため、計算より遅くなりました。今回はすべて5回以内に処理できましたが、もっと集中すると、**壊れていない写真までデッドレターに入る**おそれがあります。pushでは、断られた回数も「届けた回数」に数えられるからです。

**デッドレター**

出力のバケットへの書き込み権限を外して、一時的な失敗を作りました。

| 経過 | できごと |
|---|---|
| 0秒 | 1回目の失敗（500） |
| 14秒・29秒・50秒・71秒 | 2〜5回目（間隔が少しずつ延びる） |
| 2分以内 | デッドレターのトピックに入った |

やり直しの間隔を10〜60秒にしたので、数分で気づけます。間隔を長くすると、気づくのも遅れます。

!!! question "考えてみよう　`CG01-EVNT-002-Q2`"

    お祭りの直後（1秒に50枚が10分）に、何が起きるかを考えます。

    - `--max-instances 10`のままだと、断られるリクエストはどうなりますか。デッドレターに入る写真は出そうですか。
    - 壊れていない写真をデッドレターに入れないために、どんな方法がありますか。それぞれ、何と引き換えになりますか。

## Claudeと答え合わせしよう

```text
CG01-EVNT-002-H2
deploy.sh の権限を見て、処理用とトリガー用のサービスアカウントに、要らない権限が付いていないか確かめてください。
```

!!! essential "ここが大事"

    - pushでは、受け手の状態コードがやり直しの合図。ずっと失敗するものは2xxで終える
    - pushは、受け手がふさがっていると断られ、その回数も数えられる。最大インスタンスと配信回数を合わせて決める
    - エラーの文面より、渡している値そのものを確かめる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Service account ... does not exist` | 渡している名前に、空白や改行が入っていないか |
| トリガーの作成で、Eventarcのエージェントの権限不足 | APIを有効にした直後なら、数分待ってやり直す |
| `The request was aborted after waiting too long for an available instance` | `--max-instances`と`--concurrency`。集中の量と合っているか |
| 2回目の書き込みで403 | 出力のバケットの権限が`objectCreator`になっていないか（上書きには削除の権限も要る） |
| イベントが届かない | バケットとトリガーのリージョンが同じか |

## 片付け

```bash
PROJECT_ID=自分のプロジェクトID SUFFIX=deployのときと同じ文字 bash cleanup.sh
```

トリガーを消すと、Eventarcが作ったPub/Subのトピックとサブスクリプションも消えます。Firestoreの`photos`のドキュメントも消します。Cloud Storageのエージェントに付けた`pubsub.publisher`は、ほかの章でも使うので残しています。

!!! next "次のレッスン"

    次のレッスンでは、いくつもの手順を、失敗とやり直しを含めてつなぐ「ワークフロー」を作ります。
