---
id: CA01-CAP-001
title: 提案依頼書を読み、要件と構成を決める：見積もり・比べる案・リスク
level: クラウド
area: 総合プロジェクト
required: true
time_min: 180
cost: 0円（クラウドは使わない）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "AWS Well-Architected Framework"
    url: "https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html"
  - title: "AWS Lambda pricing"
    url: "https://aws.amazon.com/lambda/pricing/"
  - title: "Amazon DynamoDB pricing for on-demand capacity"
    url: "https://aws.amazon.com/dynamodb/pricing/on-demand/"
  - title: "Amazon API Gateway pricing"
    url: "https://aws.amazon.com/api-gateway/pricing/"
  - title: "Lambda function scaling（concurrency）"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/lambda-concurrency.html"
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
| `aws/16-cap/01-proposal/rfp.md` | 最初からある（あおば市の提案依頼書） |
| `aws/16-cap/data/prices.yml` | 最初からある（東京の単価。2026年12月に価格表で確かめた） |
| `aws/16-cap/01-proposal/proposal.yml` | 自分で作る（`CA01-CAP-001-H1`） |
| `aws/16-cap/01-proposal/estimate.py` | 自分で作る（`CA01-CAP-001-H2`） |
| `aws/16-cap/01-proposal/architecture.drawio` | 自分で描く（`CA01-CAP-001-D1`） |

## 案件の場面

!!! case "月曜9時の電話をなくしたい"

    **ごみ減量課 森さん：** 毎週月曜の9時になると、電話が鳴りやみません。オンラインで予約できるようにしたいんです。
    **森さん：** 枠は1つの日・地区で40件です。41件目を受けてしまうと、収集の車に積めません。
    **先輩 真壁さん：** まずRFPを読んで、要件を表にしよう。作る前に、何ができたら合格かを森さんと決めておく。

`rfp.md`を読んでから進みます。

## まず想像で構成図を描こう　`CA01-CAP-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `aws/16-cap/01-proposal/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「AWS」と検索し、「AWS 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py aws/16-cap/01-proposal/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `rfp.md`の要件を満たす、AWSの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 市民が空きを見て、予約し、取り消すまでの道（画面は市の別の業者が作る）
    - どんなに混んでも、1つの日付・地区で40件を超えない仕組みと、前の日まで戻せるデータ
    - 1年残す記録と、止まったときに市の担当者が気づく仕組み

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. **市民**は、市の別の業者が作る画面から、予約のAPIを呼ぶ
    2. **API Gateway**（HTTP API）が受ける。いたずらで費用が増えないよう、全体で毎秒50件まで（瞬間100件）に絞る
    3. 1つの**Lambda**が、4つのルート（空きを見る・予約する・予約を見る・取り消す）を受ける
    4. Lambdaは、**DynamoDB**の枠の項目と予約の項目を、条件付きのトランザクションで書く。40件を超えない。名前や住所は入れない
    5. DynamoDBは、PITRで35日まで戻せる（前の日まで戻せる）
    6. ログは**CloudWatch Logs**に365日残す。5xx・遅さのアラームが**市の担当者**に知らせる。構成はすべて**Terraform**で残す

### 確かめる

```bash
cd 1-workspace
python check.py CA01-CAP-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CA01-CAP-001-D1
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
| API Gateway（HTTP API） | 1回 | 100万回で$1.29 |
| Lambda（arm64） | 1回と、メモリ×時間 | 100万回で$0.20、1GB秒で$0.0000133334 |
| DynamoDB（オンデマンド） | 書き込み・読み込みのユニット | 100万ユニットで書き込み$0.715、読み込み$0.1425 |

予約は、枠の項目と予約の項目の2つをトランザクションで書きます。トランザクションの書き込みは、ふつうの2倍のユニットです。1回の予約で4ユニットになります。

### 4. 同時にいくつ動くか

いちばん多いとき、毎秒20件・1件0.12秒なら、同時に動くのは20×0.12＝2.4、切り上げて3です。この数を、Lambdaの同時実行の上限と比べます。このコースのアカウントの上限は、**10**でした。新しいアカウントの上限は、もっと小さいこともあります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆提案依頼書（RFP） | お客さまが「こういうものを作ってほしい」と業者に出す文書 |
| ☆非機能の要件 | 速さ・止まらなさ・戻せること・費用など、機能以外に守ること |
| ☆受け入れの条件 | 何ができたら合格かを、確かめられる形で書いたもの |
| ☆同時実行数 | 同じ時に動いている関数の数。上限を超えると断られる |

## 要件と提案を書こう　`CA01-CAP-001-H1`

**作るファイル：** `aws/16-cap/01-proposal/proposal.yml`

<!-- design:aws/16-cap/01-proposal/proposal.yml -->
**`proposal.yml`の設計**

1. `requirements.functional`：F1〜F4。それぞれ`id`・`what`・`accept`（合格の条件）。
2. `requirements.non_functional`：守ることを数で書く。数はRFPから。
    - `capacity_per_slot`・`latency_p95_ms`・`availability_percent`・`peak_rps`・`rpo_hours`
    - `log_retention_days`・`budget_yen_per_month`・`store_personal_data`・`iac`
3. `estimate_inputs`：月の回数（`traffic`）、Lambdaのメモリと時間、DynamoDBのユニット、ログ、アラームの数。
4. `options`：2つ以上。それぞれ`what`・`monthly_yen`・`good`・`bad`。
5. `choice`と`why`。選んだ案は予算に収まること。
6. `architecture`・`risks`（4つ以上。それぞれ`mitigation`）・`out_of_scope`（画面を入れる）・`assumptions`・`schedule`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-CAP-001-H1
```

## 見積もりのプログラム　`CA01-CAP-001-H2`

**作るファイル：** `aws/16-cap/01-proposal/estimate.py`

<!-- design:aws/16-cap/01-proposal/estimate.py -->
**`estimate.py`の設計**

1. `requests(traffic)`：ルートごとの月の回数（`reserve`・`view`・`lookup`・`cancel`）。
2. `cost_items(inputs, prices)`：`api`・`lambda`・`dynamodb`・`logs`・`alarms`のドル。単価は`prices.yml`から読む。
3. `total_yen(items, prices)`：合計を、`prices.yml`の`yen_per_usd`で円にし、整数に丸める。
4. `peak_concurrency(rps, avg_ms)`：同時に動く数。切り上げる。
5. `main`：`proposal.yml`と`prices.yml`を引数で受け取り、項目ごとの額と合計、同時実行数を出す。予算を超えたら終了コード1。
<!-- /design -->

```bash
python check.py CA01-CAP-001-H2
cd aws/16-cap/01-proposal
python estimate.py proposal.yml ../data/prices.yml
```

```text
  api          0.0466 ドル
  lambda       0.0217 ドル
  dynamodb     0.0211 ドル
  logs         0.0835 ドル
  alarms       0.4000 ドル
合計 約86円 / 予算 5000円
山のときの同時実行：約3
```

いちばん大きいのはアラーム（4つで$0.40）です。APIやLambdaは、月に数円しかかかりません。予算の5,000円に、十分収まります。

比べる案の「ALB＋Fargate＋RDS」は、1日中動くので月に約9,300円です。予算を超えるので、サーバーレスを選びます。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 見積もりが大きすぎる・小さすぎる | 月の回数か、1回あたりのユニットを確かめる。トランザクションは2倍 |
| 要件が「速く」「止まらない」だけ | 数で書く。試験で確かめられる形にする |
| 何でも作ろうとしてしまう | RFPにないもの（画面・通知）は`out_of_scope`に書いて、合意する |

!!! question "考えてみよう　`CA01-CAP-001-Q1`"

    森さんが「SMSで予約の確認を送れませんか」と言いました。RFPにはありません。どう答えますか。

!!! question "考えてみよう　`CA01-CAP-001-Q2`"

    見積もりは約86円で、予算の5,000円よりずっと小さくなりました。それでも予算を書いておく意味は何でしょうか。

## Claudeと答え合わせしよう

```text
CA01-CAP-001-H1
proposal.yml のリスクを見て、森さんに説明する順番を一緒に考えてください。
```

!!! essential "ここが大事"

    - RFPの文を、機能の要件と、数で書く守ることに分ける
    - 要件ごとに合格の条件を書き、あとの試験と点検で使う
    - 使われ方から月の回数を出し、単価を掛けて見積もる
    - 2つ以上の案を比べ、選んだ理由を書く
    - 同時実行の上限のような「アカウントの決まり」も、リスクに入れる

## 片付け

このレッスンでは、クラウドに何も作りません。

!!! next "次のレッスン"

    次は、提案した構成を作ります。予約が40件を超えない仕組みを、DynamoDBのトランザクションで作ります。
