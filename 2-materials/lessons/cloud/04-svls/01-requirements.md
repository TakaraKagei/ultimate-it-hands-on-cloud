---
id: C01-SVLS-001
title: 要件と設計：集中・定員・二重申し込みを、キーと取引で守る
level: クラウド
area: サーバーレスのAPI
required: true
time_min: 150
cost: 無料（設計と見積もりだけ）
clouds: [aws, gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Amazon DynamoDB transactions（Capacity management for transactions）"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html"
  - title: "Best practices for designing and using partition keys effectively（DynamoDB）"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html"
  - title: "Firestore best practices（Updates to a single document）"
    url: "https://cloud.google.com/firestore/native/docs/best-practices"
  - title: "Distributed counters（Firestore）"
    url: "https://cloud.google.com/firestore/docs/solutions/counters"
  - title: "User pool feature plans（Amazon Cognito）"
    url: "https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-sign-in-feature-plans.html"
  - title: "Amazon Cognito pricing"
    url: "https://aws.amazon.com/cognito/pricing/"
  - title: "Identity Platform pricing"
    url: "https://cloud.google.com/identity-platform/pricing"
---

# 要件と設計：集中・定員・二重申し込みを、キーと取引で守る

## このページでできるようになること

- 去年の障害の原因を、コードから見つけて説明できる（「数えてから書く」の競合）
- NoSQLのキーを、「どう読むか・どう書くか」から決められる
- 定員と二重申し込みを、条件付きの取引で守る設計ができる
- 同じ要件でも、DynamoDBとFirestoreの限界の違いで設計が変わることを説明できる
- 料金のプランの既定の値が、予算を超える原因になることを、数字で見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `04-svls/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `04-svls/01-requirements/last_year.md` | 最初からある（去年の受付の報告書と、委託先のコード） |
| `04-svls/01-requirements/pricing.yml` | 最初からある（料金） |
| `04-svls/01-requirements/design.yml` | 自分で作る（`C01-SVLS-001-H1`） |
| `04-svls/01-requirements/estimate.yml` | 自分で作る（`C01-SVLS-001-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。クラウドには何も作らない |
| かかる時間 | 読む・考える・書くで約2時間半 |

## 案件の場面

!!! case "去年は、定員を12人超えた"

    **お客さま 佐伯さん：** 去年は、受付開始の直後につながらなくなり、そのうえ定員を12人超えてしまいました。委託先は「アクセスが想定の10倍だったから」と言っています。
    **先輩 真壁さん：** つながらなかったのは、サーバーの数の問題です。でも、定員を超えたのは別の問題です。コードを見せてください。サーバーを100台にしても、このコードなら超えます。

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

Firestoreには、決まった上限の数字はありません。ただし、1つのドキュメントを更新できる速さには限りがあり、ドキュメントの説明では負荷試験で確かめるよう勧めています。数え上げの例（分散カウンター）でも、「1つのシャードは1秒に1回くらいの更新」として、ドキュメントを分けています。そこで、定員を20個の「枠のドキュメント」に分けて持ちます（ハーフなら100人ずつ）。合計が定員なので、超えません。実際にどうなるかは、03と04で試します。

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

!!! question "考えてみよう　`C01-SVLS-001-Q1`"

    委託先は「アクセスが想定の10倍だったため」と説明しています。

    - 定員を超えたことについて、この説明は正しいですか。サーバーを10倍にしていたら、超えなかったでしょうか。
    - 同じ`last_year.md`のコードのまま、定員を超えないようにする方法を、データベースの機能で2つ挙げてください。

## 自分で書いてみよう　`C01-SVLS-001-H1`

**作るファイル：** `04-svls/01-requirements/design.yml`

<!-- design:04-svls/01-requirements/design.yml -->
**`design.yml`の設計**

1. `platform`：AWS（`api`・`compute`・`data`・`auth`）とGoogle Cloud、`reason`、`rejected`。
2. `access_patterns`：`id`・`name`・`keys`を4つ以上。
3. `table`：
    - `name`・`partition_key`・`sort_key`・`billing_mode`
    - `items`：`counter`と`entry`の`pk`・`sk`・`attributes`
    - `ttl_attribute`・`point_in_time_recovery`
4. `entry_write`：
    - `method`・`conditions`（`entry`と`counter`）・`user_id_from`
    - `idempotency`（同じ種目のやり直し、別の種目）・`conflict_retry`
5. `firestore`：`counter_design`・`shards_per_category`・`reason`。
6. `auth`（AWSは`user_pool_tier`）・`throttling`・`personal_data`・`cost`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-SVLS-001-H1
```

## 自分で書いてみよう　`C01-SVLS-001-H2`

**作るファイル：** `04-svls/01-requirements/estimate.yml`

<!-- design:04-svls/01-requirements/estimate.yml -->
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
python check.py C01-SVLS-001-H2
```

!!! question "考えてみよう　`C01-SVLS-001-Q2`"

    見積もりでは、APIのリクエストの多くが「残り枠の表示」の再読み込みです。

    - 残り枠の表示を、毎回Lambdaで数えずに済ませる方法を挙げてください（R8：数秒遅れてもよい）。
    - その方法で、費用と、DynamoDBへの負荷はどう変わりますか。何か困ることはありますか。

## Claudeと答え合わせしよう

```text
C01-SVLS-001-H1
design.yml を見て、定員を超えたり二重に申し込めたりする抜け道が残っていないか、確かめてください。
```

!!! essential "ここが大事"

    - 「数えてから書く」は、集中すると必ず割り込まれる。条件付きの取引で、1回で行う
    - キーは使い方から決める。1人1件は、キーそのもので守れる
    - 会員のIDは、トークンから取る。本文の値は信じない
    - 料金のプランは既定の値のままにしない。数字で比べて選ぶ

!!! next "次のレベル"

    次のレッスンでは、この設計で、API Gateway・Lambda・DynamoDB・Cognitoを作ります。申し込みの処理は、自分で書き、テストで確かめてから載せます。
