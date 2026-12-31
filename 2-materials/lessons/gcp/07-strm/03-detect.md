---
id: CG01-STRM-003
title: 異常を見つけて知らせる：重複を数えない検知役と、続いたら鳴るアラーム
level: クラウド
area: IoTとストリーミング
required: true
time_min: 240
cost: 無料枠の中
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Push subscriptions（Pub/Sub）"
    url: "https://cloud.google.com/pubsub/docs/push"
  - title: "Log-based metrics overview（Cloud Logging）"
    url: "https://docs.cloud.google.com/logging/docs/logs-based-metrics"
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
| `gcp/07-strm/sim/sensor_sim.py` | 最初からある（センサーのシミュレーター） |
| `gcp/07-strm/03-detect/detector/rules.py`・`main.py`・`requirements.txt`・`Procfile` | 自分で作る（`CG01-STRM-003-H1`） |
| `gcp/07-strm/03-detect/monitoring/`・`deploy.sh`・`cleanup.sh` | 自分で作る（`CG01-STRM-003-H2`） |

02のレッスンで作ったトピックが、残っている前提です。

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料枠の中（Cloud Run・Firestore・Cloud Monitoring） |
| かかる時間 | 作るのは10分ほど。試すのは、暑くなるまで・止まって鳴るまでで1回20分ほど |
| 作るもの | Cloud Run1つ、pushのサブスクリプション1つ、ログベースの指標1つ、アラート2つ（デッドレターのトピックは02で作ったもの） |

!!! mydiagram "今回作るアーキテクチャ"

    07章の最初のレッスンで描いた自分の構成図（`gcp/07-strm/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の下の道（push・Cloud Run・Firestore・アラート）です
    - 届けられなかった値の行き先（デッドレターのトピック）を、図に描き足そう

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

    **例えが合わないところ：** 見回りの係は1人ですが、Cloud Runは同時に何台も動けます。同じ手紙を2人が同時に読むこともあるので、帳面への書き込みは「まだなければ書く」を1回の操作で行います。

```mermaid
flowchart LR
  T["Pub/Sub"] -->|push<br>1件ずつ| R["Cloud Run<br>検知役"]
  R -->|暑い値だけ<br>create| FS[("Firestore<br>数えた値")]
  R -->|msg=hot の<br>ログ| LM["ログベースの指標"]
  LM --> AP["アラート<br>棟ごと"]
  T -.->|5回失敗| DL["デッドレター"]
```

## 仕組みを知ろう

### 1. 判定のルールを、クラウドから切り離す

`rules.py`に、値を読む（`parse`）と判定する（`judge`）を書きます。クラウドのライブラリを使わないので、手元でテストできます。検知役の`main.py`は、これを呼ぶだけにします。

| 判定 | 条件 |
|---|---|
| 壊れた値（`BadReading`） | JSONでない、項目がない、時刻が読めない、タイムゾーンがない |
| 遅れ（`late`） | いまより2分以上前に測った値。知らせない（数だけ記録） |
| 暑い（`hot`） | 35℃以上 |
| 重複を見分ける名前（`key`） | `device_id#seq#measured_at` |

### 2. pushで受けるCloud Runの返し方

Pub/Subのpushは、値を1件ずつHTTPのPOSTでCloud Runに届けます。Cloud Runが返すコードで、Pub/Subの次の動きが決まります。

| 返すもの | Pub/Subの動き | 使う場面 |
|---|---|---|
| 2xx（204など） | 届いたことにする | ふつうの値、壊れた値（直らないので、送り直させない） |
| 500など | 間隔を空けて送り直す | 一時的な失敗（Firestoreが使えないなど） |
| 決めた回数失敗 | デッドレターのトピックへ移す | 送り直しても直らなかった値を、あとで調べる |

壊れた値に500を返すと、デッドレターに行くまで、同じ値で何回もCloud Runが呼ばれます。直らない失敗は、記録して204を返します。

Cloud Runは、認証なしでは呼べないようにします。pushには、サービスアカウントのIDトークンを付け、そのサービスアカウントに、このサービスだけの`run.invoker`を付けます。

### 3. 1回だけ数える

Firestoreの`create`は、同じ名前の文書があると`AlreadyExists`で失敗します。「まだなければ書く」が1回の操作になるので、重複と分かります。

確かめるのは暑い値だけです。全部の値を書くと、書き込みは月に約930万回です。Firestoreの無料枠（1日2万回）を、大きく超えます。書いた記録は、TTLで1日たつと消えるようにします（TTLで消えるのは、たいてい24時間以内で、ぴったりではありません）。

### 4. ログベースの指標とアラート

Cloud Runの検知役が`{"severity": "ERROR", "msg": "hot", "house": "H05", …}`という1行のJSONを書きます。ログベースの指標で、`msg="hot"`の行を棟（`house`）のラベル付きで数えます。アラートは、棟ごとに「1分に3件以上」が再テストの時間（`duration`）続いたら開きます。

止まったことは、Pub/Subのトピックの`send_message_operation_count`がないこと（`conditionAbsent`）で見ます。応答コード（`response_code`）ごとに系列が分かれるので、合計してから見ます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>冪等（べきとう） | 同じ操作を何回しても、1回と同じ結果になること。ここでは、同じ値を何回受け取っても1回だけ数える |
| <span class="term-star">★</span>ログベースの指標 | 条件に合うログの行を数えて、Cloud Monitoringの指標にしたもの |
| ☆デッドレタートピック | 決めた回数送っても受け取られなかった値を、移しておくトピック |

!!! question "考えてみよう　`CG01-STRM-003-Q1`"

    検知役に、ある値で必ず例外になるバグが入ってしまいました。Cloud Runは、その値に500を返し続けます。

    - デッドレターのトピックを付けていないと、その値はどうなりますか。Cloud Runと料金には、何が起きますか。
    - この設計では、どの設定とコードが、それを防いでいますか。

## 自分で書いてみよう　`CG01-STRM-003-H1`

**作るファイル：** `gcp/07-strm/03-detect/detector/`の`rules.py`・`main.py`・`requirements.txt`・`Procfile`

`detector/`には、`.python-version`も置きます。

<!-- design:gcp/07-strm/03-detect/detector/main.py -->
**判定のルールと検知役**

1. `rules.py`：
    - `HOT_C = 35.0`・`LATE_S = 120`、`BadReading`、`parse(raw)`
    - `judge(r, now)`（`key`・`house`・`hot`・`late`・`future`・`delay_s`）
2. `main.py`（Flask）：pushのJSONから`message.data`を取り出して`parse`。
    - 壊れた値は記録して204
    - 遅れは記録だけ。暑い値はFirestoreの`create`で初めてなら、`severity: ERROR`・`msg: hot`のログ
    - 予期しない失敗は例外のまま（500になり、Pub/Subが送り直す）
3. `Procfile`：`gunicorn`で`main:app`を動かす。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-STRM-003-H1
```

## 自分で書いてみよう　`CG01-STRM-003-H2`

**作るファイル：** `gcp/07-strm/03-detect/monitoring/`の3つ、`deploy.sh`・`cleanup.sh`

<!-- design:gcp/07-strm/03-detect/deploy.sh -->
**アラートと、作る手順**

1. `monitoring/hot_metric.yaml`：ログベースの指標`uitho-hinata-hot`（`house`のラベル）。
2. `monitoring/hot_policy.json`：棟ごとに1分の合計が2より大きい、再テスト60秒。
3. `monitoring/silent_policy.json`：トピックの送信の合計がない、120秒。
4. `deploy.sh`：
    - 検知役のサービスアカウント（`datastore.user`・`logging.logWriter`）と、pushで呼ぶサービスアカウント
    - FirestoreのTTL、Cloud Run（認証が必要・最大3台）、呼ぶ役に`run.invoker`
    - pushのサブスクリプション（IDトークン付き、10〜600秒の間隔で送り直し、5回でデッドレター）
    - 指標とアラート（同じ名前があれば作らない）
5. `cleanup.sh`：アラート、指標、サブスクリプション、Cloud Run、サービスアカウント、イメージを消す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-STRM-003-H2
cd gcp/07-strm/03-detect
PROJECT_ID=自分のプロジェクトID bash deploy.sh
```

試すときは、シミュレーターから送ります。

```bash
cd ../sim
python sensor_sim.py --minutes 7 --speed 1 --heat H05 --offline H09-N1 --flaky H02-N3 \
  --skew H07-N2:+90 --dup-rate 0.02 --sink pubsub --topic projects/自分のプロジェクトID/topics/uitho-hinata-readings
```

### 確かめる

実際に試した結果です。1回目の結果から設定を直し、もう一度確かめました。

**1回目（直す前）**

| 確かめたこと | 結果 |
|---|---|
| 最初の暑い値から、知らせまで | 約6分（12:10ごろ → 12:16:21）。要件の5分を超えた |
| 重複チェックの書き込み | 全部の値 |
| 止まってから、知らせまで | 約12分半（途絶え5分） |
| 気づいたこと | 「止まった」が、昔の失敗の系列（`response_code=invalid_argument`）の途絶えで開いた |

**直したこと**

- 重複を確かめるのは、暑い値だけにした
- 暑さのアラートの再テストを、120秒から60秒にした
- 止まったアラートは、応答コードを合計してから見るようにした
- 2回目の試験で、暑い値が0件になった。シミュレーターを起動し直すと`seq`が1に戻り、1回目の記録とぶつかって、すべて重複と判断されていた。重複を見分ける名前に`measured_at`を足した

**直した後**

| 確かめたこと | 結果 |
|---|---|
| 最初の暑い値から、知らせまで | 4分48秒（12:53:40 → 12:58:28） |
| 暑い値 | 65件 |
| 重複チェックの書き込み | 暑い値だけ |
| 止まってから、知らせまで | 12分45秒（12:57:19 → 13:10:04）。指標が数分遅れて書かれるため、これより短くはしにくい |

途絶えを2分にした設定も試しました。値が流れ始めた直後にも開きました（指標が数分遅れて書かれるため）。

Cloud Runは、1,925回呼ばれて、課金の対象になった時間は合計16秒でした（1回約8ミリ秒）。1か月の933万回でも、約7.5万秒で無料枠の中です。

!!! question "考えてみよう　`CG01-STRM-003-Q2`"

    「全部止まったら、すぐ知りたい」という要望に、最初の設定（途絶え5分）では、止まってから鳴るまで約12分半かかりました。

    - なぜ、設定した5分より、ずっと長くかかったのでしょうか。
    - もっと早く気づくには、どんな方法がありますか。早くすると、何が困りますか。

## Claudeと答え合わせしよう

```text
CG01-STRM-003-H1
main.py を見て、同じ暑い値が「親機の送り直し」で2回届き、2台の Cloud Run が同時に受け取ったとき、Firestore とログがどうなるか一緒にたどってください。
```

!!! essential "ここが大事"

    - 判定のルールは、クラウドから切り離して手元でテストできるようにする
    - 直らない値は記録して204を返す。一時的な失敗だけ、500で送り直させる
    - 1回だけ数えるのは、数える値だけ。「まだなければ書く」を1回の操作で
    - 指標の時刻は届いた時刻に。遅れた値では鳴らさない
    - 設定の数字ではなく、実際に暑くして・止めて測った時間を約束する

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Cloud Runが403 | pushのサービスアカウントに、`run.invoker`を付けたか |
| ログベースの指標が0のまま | ログが1行のJSON（`jsonPayload`）になっているか。`msg`の綴り |
| 止まったアラートが、関係ない系列で鳴る | 応答コードごとの系列を、合計してから見ているか |
| デッドレターに値がたまらない | Pub/Subのサービスエージェントに、デッドレタートピックへの発行と、元のサブスクリプションの購読の権限があるか |

## 片付け

07章で作ったものを、すべて消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/07-strm
P=自分のプロジェクトID
(cd 03-detect && PROJECT_ID=$P bash cleanup.sh)
(cd 02-pubsub && PROJECT_ID=$P bash cleanup.sh)
gcloud pubsub topics list; gcloud run services list; bq ls
```

最後のコマンドで、`uitho-hinata`のものが残っていないことを確かめます。

!!! next "次の章"

    08章では、こもれび珈琲チェーンの売上から、需要を予測する機械学習の仕組みを作ります。
