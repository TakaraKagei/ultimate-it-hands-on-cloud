---
id: CG01-CAP-001
title: 提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク
level: クラウド
area: 総合プロジェクト
required: true
time_min: 180
cost: 0円（クラウドは使わない）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Google Cloud Well-Architected Framework"
    url: "https://cloud.google.com/architecture/framework"
  - title: "Cloud Run pricing"
    url: "https://cloud.google.com/run/pricing"
  - title: "Firestore pricing"
    url: "https://cloud.google.com/firestore/pricing"
  - title: "Maximum concurrent requests per instance（Cloud Run）"
    url: "https://cloud.google.com/run/docs/about-concurrency"
  - title: "Google Cloud Observability pricing（Logging・Monitoring）"
    url: "https://cloud.google.com/stackdriver/pricing"
---

# 提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 提案依頼書（RFP）から、機能の要件と、守ること（非機能の要件）を取り出せる
- 要件ごとに「何ができたら合格か」を書ける
- 使われ方から月の費用を見積もり、2つの案を比べて選べる
- リスクと対策、範囲の外のことを、お客さまに見える形で書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/16-cap/01-proposal/rfp.md` | 最初からある（あおば市の提案依頼書） |
| `gcp/16-cap/data/prices.yml` | 最初からある（東京の単価。2026年12月にCloud Billingのカタログで確かめた） |
| `gcp/16-cap/01-proposal/proposal.yml` | 自分で作る（`CG01-CAP-001-H1`） |
| `gcp/16-cap/01-proposal/estimate.py` | 自分で作る（`CG01-CAP-001-H2`） |
| `gcp/16-cap/01-proposal/architecture.drawio` | 自分で描く（`CG01-CAP-001-D1`） |

## 案件の場面

!!! case "月曜9時の電話をなくしたい"

    **ごみ減量課 森さん：** 毎週月曜の9時になると、電話が鳴りやみません。オンラインで予約できるようにしたいんです。
    **森さん：** 枠は1つの日・地区で40件です。41件目を受けてしまうと、収集の車に積めません。
    **先輩 真壁さん：** まずRFPを読んで、要件を表にしよう。作る前に、何ができたら合格かを森さんと決めておく。

`rfp.md`を読んでから進みます。

## まず想像で構成図を描こう　`CG01-CAP-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/16-cap/01-proposal/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/16-cap/01-proposal/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `rfp.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 市民が空きを見て、予約し、取り消すまでの道（画面は市の別の業者が作る）
    - どんなに混んでも、1つの日付・地区で40件を超えない仕組みと、前の日まで戻せるデータ
    - 1年残す記録と、止まったときに市の担当者が気づく仕組み

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. **市民**は、市の別の業者が作る画面から、予約のAPIを呼ぶ
    2. 1つの**Cloud Run functions**の関数が、4つのルート（空きを見る・予約する・予約を見る・取り消す）を受ける。いたずらで費用が増えないよう、最大10台に絞る
    3. 関数は、**Firestore**（名前付きのデータベース）の枠の文書と予約の文書を、トランザクションで書く。40件を超えない。名前や住所は入れない
    4. FirestoreのPITRで、7日まで1分ごとの時点に戻せる（前の日まで戻せる）
    5. ログは**Cloud Logging**のバケットに365日残す。5xx・遅さのアラートと稼働時間チェックが、**市の担当者**に知らせる
    6. 構成はすべて**Terraform**で残す

### 確かめる

```bash
cd 1-workspace
python check.py CG01-CAP-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-CAP-001-D1
architecture.drawio をレビューしてください。rfp.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    提案は、**家を建てる前の設計と見積もり**に似ています。

    - 施主の話（RFP）から、部屋の数や予算を書き出す（要件）
    - 木造と鉄骨の2つの案を、費用と良し悪しで比べる（比べる案）
    - 地盤が弱いかもしれない、などの心配と対策を先に言う（リスク）

    **例えが合わないところ：** 家は建てたら変えにくいですが、クラウドの構成はコードで何度でも作り直せます。

```mermaid
flowchart LR
  RFP["rfp.md<br>市の依頼"] --> REQ["要件<br>機能・守ること"]
  REQ --> EST["estimate.py<br>月の費用"]
  EST --> OPT["比べる案<br>サーバーレス・コンテナ"]
  OPT --> PRO["proposal.yml<br>選んだ案・リスク・範囲"]
```

## 仕組みを知ろう

### 1. 機能の要件と、守ること

RFPの文を、2つに分けます。

| 種類 | 例（このRFP） | 書き方 |
|---|---|---|
| 機能の要件 | 空きを見る・予約する・見る・取り消す | 何をするか。合格の条件（`accept`）も |
| 守ること（非機能） | 40件を超えない・95%が1秒以内・前の日に戻せる | 数で書く。あとで試験で確かめる |

数で書いておくと、レッスン03の試験とレッスン04の点検で、そのまま使えます。

### 2. 使われ方から、月の回数を出す

| 使われ方 | 月の回数の出し方 |
|---|---|
| 予約 | （月曜の600件＋1日100件×7日）×52週÷12か月＝約5,633件 |
| 空きを見る | 予約の5倍 |
| 予約を見る・取り消す | RFPにないので、仮に決めて「前提」に書く |

### 3. 1回あたりの費用

| もの | 1回あたり | 東京の単価 |
|---|---|---|
| Cloud Run functions（リクエストごとの課金） | 1回と、vCPU×時間・メモリ×時間 | 100万回で$0.40、1 vCPU秒で$0.000024、1GiB秒で$0.0000025 |
| Firestore（Standard） | 文書の読み取り・書き込み | 100万回で読み取り$0.38、書き込み$1.15 |
| Cloud Logging | 取り込んだ量 | 1GiBで$0.50（毎月50GiBまでは無料） |

Firestoreは、読んだ文書・書いた文書の数で払います。予約は、枠と予約の文書を読み（2回）、枠の数を増やして予約を作ります（2回）。空きを見ると、5地区の文書を読むので5回です。無料の分は、見積もりに入れていません（多めに見積もる）。

### 4. 同時にいくつ処理するか

いちばん多いとき、毎秒20件・1件0.12秒なら、同時に処理するのは20×0.12＝2.4、切り上げて3です。Cloud Run functionsは、1台で同時に何件まで受けるか（同時実行）を決められます。80件にすれば、山でも1台で足ります。最大の台数を10にして、いたずらで費用が増えすぎないようにします。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆提案依頼書（RFP） | お客さまが「こういうものを作ってほしい」と業者に出す文書 |
| ☆非機能の要件 | 速さ・止まらなさ・戻せること・費用など、機能以外に守ること |
| ☆受け入れの条件 | 何ができたら合格かを、確かめられる形で書いたもの |
| ☆同時実行（Cloud Run） | 1台が同時に受けるリクエストの数。既定は1で、最大1000まで決められる |

## 要件と提案を書こう　`CG01-CAP-001-H1`

**作るファイル：** `gcp/16-cap/01-proposal/proposal.yml`

<!-- design:gcp/16-cap/01-proposal/proposal.yml -->
**`proposal.yml`の設計**

1. `requirements.functional`：F1〜F4。それぞれ`id`・`what`・`accept`（合格の条件）。
2. `requirements.non_functional`：守ることを数で書く。数はRFPから。
    - `capacity_per_slot`・`latency_p95_ms`・`availability_percent`・`peak_rps`・`rpo_hours`
    - `log_retention_days`・`budget_yen_per_month`・`store_personal_data`・`iac`
3. `estimate_inputs`：月の回数（`traffic`）、関数のvCPU・メモリ・時間、Firestoreの読み取り・書き込みの回数、ログ、アラートのポリシーの数。
4. `options`：2つ以上。それぞれ`what`・`monthly_yen`・`good`・`bad`。
5. `choice`と`why`。選んだ案は予算に収まること。
6. `architecture`・`risks`（4つ以上。それぞれ`mitigation`）・`out_of_scope`（画面を入れる）・`assumptions`・`schedule`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-CAP-001-H1
```

## 見積もりのプログラム　`CG01-CAP-001-H2`

**作るファイル：** `gcp/16-cap/01-proposal/estimate.py`

<!-- design:gcp/16-cap/01-proposal/estimate.py -->
**`estimate.py`の設計**

1. `requests(traffic)`：ルートごとの月の回数（`reserve`・`view`・`lookup`・`cancel`）。
2. `cost_items(inputs, prices)`：`run`・`firestore`・`logs`・`alerts`のドル。単価は`prices.yml`から読む。
3. `total_yen(items, prices)`：合計を、`prices.yml`の`yen_per_usd`で円にし、整数に丸める。
4. `peak_concurrency(rps, avg_ms)`：同時に動く数。切り上げる。
5. `main`：`proposal.yml`と`prices.yml`を引数で受け取り、項目ごとの額と合計、同時実行数を出す。予算を超えたら終了コード1。
<!-- /design -->

```bash
python check.py CG01-CAP-001-H2
cd gcp/16-cap/01-proposal
python estimate.py proposal.yml ../data/prices.yml
```

```text
  run          0.1238 ドル
  firestore    0.0724 ドル
  logs         0.0344 ドル
  alerts       0.0000 ドル
合計 約35円 / 予算 5000円
山のときに同時に処理する数：約3
```

いちばん大きいのは関数（約19円）です。予算の5,000円に、十分収まります。

アラートのポリシーは、2026年12月の時点では料金がかかりません。価格のページには、2027年9月1日より前には課金を始めないとあります。始まると、条件で使うメトリクス1つにつき月$0.35です。4つすべてにかかっても月に約210円で、予算に収まります（外からの確認のメトリクスは課金されない）。

比べる案の「ロードバランサ＋Cloud Run（最小1台）＋Cloud SQL」は、1日中動くので月に約8,000円の目安です。予算を超えるので、サーバーレスを選びます。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 見積もりが大きすぎる・小さすぎる | 月の回数か、1回あたりの読み取り・書き込みの数を確かめる |
| 要件が「速く」「止まらない」だけ | 数で書く。試験で確かめられる形にする |
| 何でも作ろうとしてしまう | RFPにないもの（画面・通知）は`out_of_scope`に書いて、合意する |

!!! question "考えてみよう　`CG01-CAP-001-Q1`"

    森さんが「SMSで予約の確認を送れませんか」と言いました。RFPにはありません。どう答えますか。

!!! question "考えてみよう　`CG01-CAP-001-Q2`"

    見積もりは約35円で、予算の5,000円よりずっと小さくなりました。それでも予算を書いておく意味は何でしょうか。

## Claudeと答え合わせしよう

```text
CG01-CAP-001-H1
proposal.yml のリスクを見て、森さんに説明する順番を一緒に考えてください。
```

!!! essential "ここが大事"

    - RFPの文を、機能の要件と、数で書く守ることに分ける
    - 要件ごとに合格の条件を書き、あとの試験と点検で使う
    - 使われ方から月の回数を出し、単価を掛けて見積もる
    - 2つ以上の案を比べ、選んだ理由を書く
    - 最大の台数のような「費用を守るための上限」も、山で足りるかをリスクに入れる

## 片付け

このレッスンでは、クラウドに何も作りません。

!!! next "次のレッスン"

    次は、提案した構成を作ります。予約が40件を超えない仕組みを、Firestoreのトランザクションで作ります。
