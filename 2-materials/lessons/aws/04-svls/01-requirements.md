---
id: CA01-SVLS-001
title: 要件と設計：集中・定員・二重申し込みを、キーと取引で守る
level: クラウド
area: サーバーレスのAPI
required: true
time_min: 180
cost: 無料（設計と見積もりだけ）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Amazon DynamoDB transactions（Capacity management for transactions）"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html"
  - title: "Best practices for designing and using partition keys effectively（DynamoDB）"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html"
---

# 要件と設計：集中・定員・二重申し込みを、キーと取引で守る

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 去年の障害の原因を、コードから見つけて説明できる（「数えてから書く」の競合）
- NoSQLのキーを、「どう読むか・どう書くか」から決められる
- 定員と二重申し込みを、条件付きの取引で守る設計ができる
- 1つの項目に書き込みが集まっても、パーティションの上限に収まるかを、数字で確かめられる
- 料金のプランの既定の値が、予算を超える原因になることを、数字で見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/04-svls/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `aws/04-svls/01-requirements/last_year.md` | 最初からある（去年の受付の報告書と、委託先のコード） |
| `aws/04-svls/01-requirements/pricing.yml` | 最初からある（料金） |
| `aws/04-svls/01-requirements/design.yml` | 自分で作る（`CA01-SVLS-001-H1`） |
| `aws/04-svls/01-requirements/estimate.yml` | 自分で作る（`CA01-SVLS-001-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。クラウドには何も作らない |
| かかる時間 | 読む・考える・書くで約2時間半 |
| `aws/04-svls/01-requirements/architecture.drawio` | 自分で描く（`CA01-SVLS-001-D1`） |

## 案件の場面

!!! case "去年は、定員を12人超えた"

    **お客さま 佐伯さん：** 去年は、受付開始の直後につながらなくなり、そのうえ定員を12人超えてしまいました。委託先は「アクセスが想定の10倍だったから」と言っています。
    **先輩 真壁さん：** つながらなかったのは、サーバーの数の問題です。でも、定員を超えたのは別の問題です。コードを見せてください。サーバーを100台にしても、このコードなら超えます。

## まず想像で構成図を描こう　`CA01-SVLS-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `aws/04-svls/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「AWS」と検索し、「AWS 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py aws/04-svls/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、AWSの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 参加者が会員登録・ログインしてから、申し込みが保存されるまで
    - 受付開始の直後の集中でも、定員を超えず、二重に受け付けない形
    - 大会の担当者が、名簿を受け取るまで

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 参加者は、メールアドレスで**Cognito**に会員登録し、ログインしてトークンを受け取る
    2. 参加者は、トークンを付けて**API Gateway**（HTTP API）に申し込む。API Gatewayは、トークンを確かめる
    3. API Gatewayは、**Lambda**を呼ぶ。毎秒500件より多いと、ここで断る
    4. Lambdaは、**DynamoDB**に、申し込みと定員の数を、1つの取引（トランザクション）で書く
    5. DynamoDBは、年に1回、名簿を**S3**にエクスポートする。**大会の担当者**は、それを受け取る
    6. すべて東京リージョンに置く。個人のデータは、大会の90日後にTTLで消す

### 確かめる

```bash
cd 1-workspace
python check.py CA01-SVLS-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CA01-SVLS-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    去年の受付は、**ホワイトボードに書かれた「残り○席」を見てから、席に座りに行く**やり方です。

    - 2人が同時に「残り1席」を見て、2人とも座りに行くと、1席に2人が来る
    - 正しくは、**席の札を取った人だけが座れる**ようにする。札を取る動作と、残りを減らす動作を、1回で行う

    **例えが合わないところ：** 本物の札は目に見えますが、データベースでは「条件付きの書き込み」という約束で同じことをします。

```mermaid
sequenceDiagram
  participant A as Aさん
  participant B as Bさん
  participant DB as データベース
  Note over DB: ハーフ 1,999 / 2,000
  A->>DB: 数える → 1,999
  B->>DB: 数える → 1,999
  A->>DB: 書く（2,000件目）
  B->>DB: 書く（2,001件目） ← 定員を超える
```

## 仕組みを知ろう

### 1. 去年のコードの問題

`last_year.md`のコードは、「数える」と「書く」が別々の命令です。その間に、ほかの人の申し込みが割り込めます。開始直後のように、同じ瞬間に何百件も届くと、割り込みは必ず起きます。二重申し込みも、「同じ人がもうあるか」を確かめていないので起きました。

### 2. 使い方から、キーを決める

NoSQLでは、先に「どう読むか・どう書くか」（アクセスパターン）を並べ、それに合うキーを決めます。

| 使い方 | パーティションキー（pk） | ソートキー（sk） |
|---|---|---|
| 申し込む・自分の申し込みを見る・取り消す | `ENTRY#<会員のID>` | `RACE#<大会のID>` |
| 残り枠を見る・定員を数える | `RACE#<大会のID>` | `CAT#half`、`CAT#10k` |

申し込みのキーに会員のIDを入れると、「1人1件」をキーそのもので守れます。会員のIDは、ログインのトークン（`sub`）から取り、送られてきた本文の値は使いません。

### 3. 条件付きの取引

DynamoDBの`TransactWriteItems`で、2つの書き込みを1つにまとめます。

| 書き込み | 条件 | 外れたとき |
|---|---|---|
| 申し込みを作る | `attribute_not_exists(pk)`（まだない） | もう申し込んでいる |
| 種目の`entered`を1増やす | `entered < capacity`（まだ空きがある） | 定員に達した |

どちらかの条件が外れたら、**両方とも行われません**。数えてから書くのではなく、「空きがあれば書く」を1回で行うので、割り込みが起きません。

### 4. 同じ項目への集中

1件の申し込みで、種目の項目（`CAT#half`）は毎回書き換わります。取引は、項目ごとに「準備」と「確定」の2回書くので、毎秒150件なら毎秒300書き込みユニットです。DynamoDBの1つのパーティションは毎秒1,000書き込みユニットまでなので、収まります。

### 5. 料金のプランの既定の値

Cognitoのユーザープールは、プランを指定しないと**Essentials**になります。無料枠（月1万人）を超えた分の料金は、Essentialsが1人0.015ドル、Liteが0.0055ドルです。この案件ではLiteの機能（メールでの登録とログイン）で足ります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>アクセスパターン | データをどう読み、どう書くかの一覧。NoSQLのキーは、これから決める |
| <span class="term-star">★</span>条件付き書き込み | 「この条件のときだけ書く」という書き込み。条件が外れたら何も変わらない |
| <span class="term-star">★</span>取引（トランザクション） | 複数の書き込みを、全部行うか、全部行わないかのどちらかにする仕組み |
| ☆冪等（べきとう） | 同じ操作を何回行っても、1回行ったのと同じ結果になること |
| ☆ホットパーティション | 1つのキーに書き込みが集中し、そこだけ上限に当たること |

!!! question "考えてみよう　`CA01-SVLS-001-Q1`"

    委託先は「アクセスが想定の10倍だったため」と説明しています。

    - 定員を超えたことについて、この説明は正しいですか。サーバーを10倍にしていたら、超えなかったでしょうか。
    - 同じ`last_year.md`のコードのまま、定員を超えないようにする方法を、データベースの機能で2つ挙げてください。

## 自分で書いてみよう　`CA01-SVLS-001-H1`

**作るファイル：** `aws/04-svls/01-requirements/design.yml`

<!-- design:aws/04-svls/01-requirements/design.yml -->
**`design.yml`の設計**

1. `platform`（`api`・`compute`・`data`・`auth`）と`platform_notes`（`reason`・`rejected`）。
2. `access_patterns`：`id`・`name`・`keys`を4つ以上。
3. `table`：
    - `name`・`partition_key`・`sort_key`・`billing_mode`
    - `items`：`counter`と`entry`の`pk`・`sk`・`attributes`
    - `ttl_attribute`・`point_in_time_recovery`
4. `entry_write`：
    - `method`・`conditions`（`entry`と`counter`）・`user_id_from`
    - `idempotency`（同じ種目のやり直し、別の種目）・`conflict_retry`
5. `auth`（`user_pool_tier`・`authorizer`）・`throttling`・`personal_data`・`cost`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SVLS-001-H1
```

## 自分で書いてみよう　`CA01-SVLS-001-H2`

**作るファイル：** `aws/04-svls/01-requirements/estimate.yml`

<!-- design:aws/04-svls/01-requirements/estimate.yml -->
**`estimate.yml`の設計**

1. `assumptions`：
    - 月の利用者15,000人、APIのリクエスト60万回
    - Lambdaは256MB・平均60ミリ秒、申し込みの試み2万回、ピーク毎秒150件
2. `dynamodb`：
    - `write_units_per_entry`・`counter_item_peak_write_units_per_sec`
    - `partition_limit_write_units_per_sec`・`hot_partition_ok`
3. `cost_usd`：`api_gateway`・`lambda`・`dynamodb`・`cognito_lite`・`cognito_essentials`。
4. `total_jpy`：`with_lite`・`with_essentials`。`choice`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SVLS-001-H2
```

!!! question "考えてみよう　`CA01-SVLS-001-Q2`"

    見積もりでは、APIのリクエストの多くが「残り枠の表示」の再読み込みです。

    - 残り枠の表示を、毎回Lambdaで数えずに済ませる方法を挙げてください（R8：数秒遅れてもよい）。
    - その方法で、費用と、DynamoDBへの負荷はどう変わりますか。何か困ることはありますか。

## Claudeと答え合わせしよう

```text
CA01-SVLS-001-H1
design.yml を見て、定員を超えたり二重に申し込めたりする抜け道が残っていないか、確かめてください。
```

!!! essential "ここが大事"

    - 「数えてから書く」は、集中すると必ず割り込まれる。条件付きの取引で、1回で行う
    - キーは使い方から決める。1人1件は、キーそのもので守れる
    - 会員のIDは、トークンから取る。本文の値は信じない
    - 料金のプランは既定の値のままにしない。数字で比べて選ぶ

!!! next "次のレベル"

    次のレッスンでは、この設計で、API Gateway・Lambda・DynamoDB・Cognitoを作ります。申し込みの処理は、自分で書き、テストで確かめてから載せます。
