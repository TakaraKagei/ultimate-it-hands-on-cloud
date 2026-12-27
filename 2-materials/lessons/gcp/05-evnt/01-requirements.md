---
id: CG01-EVNT-001
title: 要件と設計：やり直し・DLQ・冪等・順番
level: クラウド
area: イベント駆動の処理
required: true
time_min: 180
cost: 無料（設計と見積もりだけ）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Pub/Sub notifications for Cloud Storage（配信の保証と順番）"
    url: "https://cloud.google.com/storage/docs/pubsub-notifications"
  - title: "Route Cloud Storage events to Cloud Run（Eventarc）"
    url: "https://cloud.google.com/eventarc/docs/run/create-trigger-storage-gcloud"
  - title: "Dead-letter topics（Pub/Sub）"
    url: "https://cloud.google.com/pubsub/docs/handling-failures"
  - title: "About instance concurrency（Cloud Run）"
    url: "https://cloud.google.com/run/docs/about-concurrency"
  - title: "Eventarc pricing"
    url: "https://cloud.google.com/eventarc/pricing"
  - title: "Cloud Storage pricing"
    url: "https://cloud.google.com/storage/pricing"
---

# 要件と設計：やり直し・DLQ・冪等・順番

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 定期実行の障害の記録から、3つの原因（遅れ・停止・二重）を説明できる
- 通知・Pub/Sub・Cloud Runをつなぎ、やり直しと行き先（デッドレター）を設計できる
- 何度届いても結果が1つになる（冪等な）処理を、キーの決め方で作れる
- 費用の大半がどこにかかるかを、見積もりで見つけ、原本の残し方を決められる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/05-evnt/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/05-evnt/01-requirements/current_system.md` | 最初からある（いまのスクリプトと、お祭りの夜の記録） |
| `gcp/05-evnt/01-requirements/pricing.yml` | 最初からある（料金） |
| `gcp/05-evnt/01-requirements/design.yml` | 自分で作る（`CG01-EVNT-001-H1`） |
| `gcp/05-evnt/01-requirements/estimate.yml` | 自分で作る（`CG01-EVNT-001-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。クラウドには何も作らない |
| かかる時間 | 読む・考える・書くで約2時間半 |
| `gcp/05-evnt/01-requirements/architecture.drawio` | 自分で描く（`CG01-EVNT-001-D1`） |

## 案件の場面

!!! case "1枚の写真で、6時間止まった"

    **お客さま 野口さん：** 壊れた写真が1枚あっただけで、朝まで全部止まりました。写真が上がったら、すぐ処理を呼べば、もう大丈夫ですよね？
    **先輩 真壁さん：** 速さは解決します。でも、止まった原因と、二重になった原因は別です。「失敗したらどうなるか」「2回届いたらどうなるか」を、先に決めましょう。

## まず想像で構成図を描こう　`CG01-EVNT-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/05-evnt/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/05-evnt/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 会員のアプリが原本を上げてから、サムネイルと表示用ができるまで
    - 同じ写真が2回届いても、投稿が1つになるための記録
    - 処理できない写真があっても、ほかを止めずに、担当者が気づくまで

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. **会員のアプリ**は、署名付きURLで、原本を**Cloud Storageの原本のバケット**に上げる。原本は公開せず、7日で消す
    2. 原本のバケットは、写真が置かれたこと（finalized）を、**Eventarc**（中はPub/Sub）に知らせる
    3. Eventarcは、写真を1件ずつ**Cloud Run**に届ける。Cloud Runは、Eventarcのサービスアカウントからしか呼べない
    4. Cloud Runは、Exifを消したサムネイルと表示用を、**Cloud Storageの公開のバケット**に書く
    5. Cloud Runは、写真のIDがまだないときだけ、**Firestore**に「投稿済み」を作る
    6. 5回届けても終わらない写真は、**デッドレターのトピック**に移る。1件でも入ったら、**アラート**が**運用の担当者**に知らせる

### 確かめる

```bash
cd 1-workspace
python check.py CG01-EVNT-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-EVNT-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    いまの仕組みは、**5分ごとに郵便受けを見に行き、手紙を1通ずつ順に処理する**やり方です。

    - 1通読めない手紙があると、その先の手紙に手を付けない
    - 前の人が終わる前に次の人が来ると、同じ手紙を2人で処理する
    - イベント駆動は、**手紙が届いたら配達員が空いている係に1通ずつ届ける**やり方。何度届けても受け取ってもらえない手紙は「保留の箱」（デッドレター）に移して、ほかを進める

    **例えが合わないところ：** 本物の郵便は1回しか届きません。クラウドの通知は「少なくとも1回」届く約束で、同じ通知が2回来ることがあります。

```mermaid
flowchart LR
  App["アプリ"] -->|"署名付きURL"| Up[("原本のバケット")]
  Up -->|"finalized"| EA["Eventarc<br>（Pub/Sub）"]
  EA -->|"1件ずつ届ける"| R["Cloud Run"]
  R -->|"320px・1280px<br>Exif なし"| Pub[("公開のバケット")]
  R -->|"まだないときだけ作る"| St[("Firestore")]
  EA -->|"5回届かない"| DL["デッドレターのトピック"]
  DL -->|"1件でも"| Al["アラート"]
```

## 仕組みを知ろう

### 1. お祭りの夜に何が起きたか

`current_system.md`のスクリプトには、3つの問題があります。

| できごと | 原因 |
|---|---|
| 最大40分の遅れ | 5分ごとに、1台が1枚ずつ順に処理する。前の実行が終わらないうちに次が始まる |
| 6時間の停止 | 例外を受け止めていない。毎回、同じ壊れた写真で止まる |
| 312件の二重投稿 | 2つの実行が同じ原本を処理した。投稿の`INSERT`に、同じ写真かを確かめる条件がない |

位置情報が残ったのは、`exif=img.info.get("exif")`で、原本のExifをそのまま付けて保存していたからです。

### 2. 通知は「少なくとも1回」、順番は保証されない

Cloud Storageのドキュメントによると、Pub/Subへの通知は「少なくとも1回」届きます。届く順番も、起きた順とは限りません。同じ通知を2回受け取ることもあります。

そこで、**2回動いても同じ結果になる**処理を作ります（冪等）。

- 出力の名前を、写真のIDから決める（`display/<photo_id>.jpg`）。2回作っても上書きになるだけ
- 「投稿済み」にするのは、Firestoreにまだないときだけ（`create`は、すでにあれば`AlreadyExists`で失敗する）
- アルバムは、処理が終わった順ではなく、撮った日時で並べる

### 3. Eventarcは、Pub/Subで届ける

EventarcでCloud Storageのイベントを受けると、裏ではPub/Subのトピックとサブスクリプションが作られます。サブスクリプションが、Cloud RunにHTTPでイベントを届けます（push）。そのサブスクリプションの設定で、次のことを決めます。

| 決めること | 設定 |
|---|---|
| 何回届けるか | デッドレターの`max_delivery_attempts`（5〜100） |
| 届けても終わらないものの行き先 | デッドレターのトピック。溜めておくサブスクリプションも付ける |
| やり直しの間隔 | `min-retry-delay`・`max-retry-delay`（すぐに戻すと、混んでいるときにさらに混む） |

Cloud Run側では、次のことを決めます。

| 決めること | 設定 |
|---|---|
| 1つのインスタンスで同時に受ける数 | `--concurrency`。画像の処理は1件でCPUを使い切るので1 |
| 同時に動くインスタンスの上限 | `--max-instances`（既定では最大100） |
| だれが呼べるか | `--no-allow-unauthenticated`にし、Eventarcのサービスアカウントにだけ`run.invoker`を付ける |

### 4. やり直す失敗と、やり直さない失敗

Cloud Runが2xxを返すと、そのイベントは終わりです。それ以外を返すと、Pub/Subがやり直します。壊れた画像は、何度やり直しても壊れたままです。やり直すと、5回分の時間と料金をむだにしてから、デッドレターに行きます。そこで、失敗を2つに分けます。

| 種類 | 例 | どうするか |
|---|---|---|
| ずっと失敗する | 壊れた画像、対応していない形式 | Firestoreに`failed`を記録し、2xxで終える |
| 一時的な失敗 | Cloud StorageやFirestoreの一時的な失敗、タイムアウト | 例外を外に出して500を返す。少し後にやり直し、5回でデッドレター |

デッドレターに入ったものは、「想定していなかった失敗」です。1件でも入ったら、アラートで知らせます。

### 5. 同じバケットに書かない

原本のバケットに、作った画像を書き出すと、その書き込みでまた`finalized`のイベントが来ます。処理が処理を呼び、止まらなくなります（再帰ループ）。原本と公開のバケットを分けます。公開の範囲も、バケットごとに分けられます。

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>イベント駆動 | 「ファイルが上がった」などのできごとをきっかけに、処理が動く作り |
| <span class="term-star">★</span>デッドレター（DLQ） | 決めた回数やり直しても終わらなかったメッセージを、移しておく場所。Pub/Subでは「デッドレターのトピック」 |
| <span class="term-star">★</span>冪等（べきとう） | 同じ操作を何回行っても、1回行ったのと同じ結果になること |
| ☆push（プッシュ） | Pub/Subのサブスクリプションが、受け手のURLにHTTPでメッセージを届けるやり方 |
| ☆Exif | 写真に付く情報（撮った日時、カメラ、位置など） |

!!! question "考えてみよう　`CG01-EVNT-001-Q1`"

    野口さんは「写真が上がったら、すぐ処理を呼べばいい」と考えています。

    - イベントで処理を呼ぶ作りにすると、お祭りの夜の3つの問題（遅れ・停止・二重）は、それぞれ解決しますか。
    - Pub/Subのやり直しとデッドレターがあっても、解決しない問題はどれですか。それは何で解決しますか。

## 自分で書いてみよう　`CG01-EVNT-001-H1`

**作るファイル：** `gcp/05-evnt/01-requirements/design.yml`

<!-- design:gcp/05-evnt/01-requirements/design.yml -->
**`design.yml`の設計**

1. `platform`：`trigger`・`transport`・`compute`・`state`・`reason`・`rejected`（定期実行の延長など）。
2. `buckets`：`upload`・`public`・`same_bucket`・`reason`・`upload_lifecycle_days`。
3. `delivery`：
    - `dead_letter_topic`・`max_delivery_attempts`・`retry_delay_s`（`min`・`max`）
    - `dead_letter_hold_subscription`・`alarm`
4. `cloud_run`：`timeout_s`・`memory_gib`・`cpu`・`concurrency`・`max_instances`・`allow_unauthenticated`。
5. `errors`：`permanent`と`transient`の`examples`・`action`。
6. `idempotency`（`photo_id_from`・`output_keys`・`state_write`・`feed_post`）・`privacy`・`ordering`。
7. `identity`：処理のサービスアカウントと、Eventarcのサービスアカウントに、それぞれ何を許すか。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-EVNT-001-H1
```

## 自分で書いてみよう　`CG01-EVNT-001-H2`

**作るファイル：** `gcp/05-evnt/01-requirements/estimate.yml`

<!-- design:gcp/05-evnt/01-requirements/estimate.yml -->
**`estimate.yml`の設計**

1. `assumptions`：
    - 月30万枚、原本4MB、出力0.33MB
    - Cloud Runは1 vCPU・1GiB・1枚1.2秒（`seconds_per_photo`・`vcpu`・`memory_gib`）
    - ピークは毎秒50枚が10分
2. `storage_gb`：`originals_30_days`・`originals_7_days`・`outputs_first_month`。
3. `cost_usd`：
    - `storage_originals_30_days`・`storage_originals_7_days`・`storage_outputs`
    - `class_a`（1枚3回の書き込み）・`class_b`（原本の読み出し）
    - `cloud_run`（無料枠を超えた分）・`firestore`・`pubsub`・`eventarc`
4. `total_jpy`：`originals_30_days`・`originals_7_days`。`choice`。
5. `peak`：
    - `needed_instances`・`photos_in_peak`
    - `with_max_instances_10`（`photos_per_sec`・`minutes_to_catch_up_after_peak`）・`action`
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-EVNT-001-H2
```

!!! question "考えてみよう　`CG01-EVNT-001-Q2`"

    見積もりでは、原本を30日残すと、5,000円を超えました（約6,100円）。原本を7日で消すことにします。

    - 7日で消すと、どんな困りごとが起きますか。お客さまに、何を確かめますか。
    - 原本を消さずに、費用を下げる方法はありますか。何と引き換えになりますか。

## Claudeと答え合わせしよう

```text
CG01-EVNT-001-H1
design.yml を見て、同じ写真が2回届いたときと、壊れた写真が届いたときに、何が起きるか一緒にたどってください。
```

!!! essential "ここが大事"

    - 通知は少なくとも1回、順番は保証されない。2回動いても同じ結果になるように作る
    - Pub/Subで、やり直しの回数・間隔・行き先を決め、Cloud Runで同時に動く数を決める。デッドレターは見張る
    - ずっと失敗するものはやり直さない。記録して先へ進む
    - 費用の大半は、計算ではなく保存にかかることがある。見積もりで確かめる

!!! next "次のレッスン"

    次のレッスンでは、この設計で、Cloud Storage・Eventarc・Cloud Run・Firestoreを作ります。画像の処理は自分で書き、壊れた画像や2回の通知を、本物で試します。
