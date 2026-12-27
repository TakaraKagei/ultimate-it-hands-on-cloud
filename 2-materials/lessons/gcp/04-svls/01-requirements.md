---
id: CG01-SVLS-001
title: 要件と設計：集中・定員・二重申し込みを、置き方とトランザクションで守る
level: クラウド
area: サーバーレスのAPI
required: true
time_min: 180
cost: 無料（設計と見積もりだけ）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Transactions and batched writes（Firestore）"
    url: "https://firebase.google.com/docs/firestore/manage-data/transactions"
  - title: "Firestore pricing（読み取りの数え方・集計クエリ）"
    url: "https://cloud.google.com/firestore/pricing"
  - title: "Manage data retention with TTL policies（Firestore）"
    url: "https://cloud.google.com/firestore/docs/ttl"
  - title: "Identity Platform pricing"
    url: "https://cloud.google.com/identity-platform/pricing"
---

# 要件と設計：集中・定員・二重申し込みを、置き方とトランザクションで守る

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 去年の障害の原因を、コードから見つけて説明できる（「数えてから書く」の競合）
- Firestoreのドキュメントの置き方を、「どう読むか・どう書くか」から決められる
- 定員と二重申し込みを、トランザクションで守る設計ができる
- 1つのドキュメントに書き込みが集まる問題を、枠を分けて避けられる
- 読み方（1つずつ読むか、集計するか）で読み取りの料金が変わることを、数字で見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/04-svls/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/04-svls/01-requirements/last_year.md` | 最初からある（去年の受付の報告書と、委託先のコード） |
| `gcp/04-svls/01-requirements/pricing.yml` | 最初からある（料金） |
| `gcp/04-svls/01-requirements/design.yml` | 自分で作る（`CG01-SVLS-001-H1`） |
| `gcp/04-svls/01-requirements/estimate.yml` | 自分で作る（`CG01-SVLS-001-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。クラウドには何も作らない |
| かかる時間 | 読む・考える・書くで約2時間半 |
| `gcp/04-svls/01-requirements/architecture.drawio` | 自分で描く（`CG01-SVLS-001-D1`） |

## 案件の場面

!!! case "去年は、定員を12人超えた"

    **お客さま 佐伯さん：** 去年は、受付開始の直後につながらなくなり、そのうえ定員を12人超えてしまいました。委託先は「アクセスが想定の10倍だったから」と言っています。
    **先輩 真壁さん：** つながらなかったのは、サーバーの数の問題です。でも、定員を超えたのは別の問題です。コードを見せてください。サーバーを100台にしても、このコードなら超えます。

## まず想像で構成図を描こう　`CG01-SVLS-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/04-svls/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/04-svls/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 参加者が会員登録・ログインしてから、申し込みが保存されるまで
    - 受付開始の直後の集中でも、定員を超えず、二重に受け付けない形
    - 大会の担当者が、名簿を受け取るまで

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 参加者は、メールアドレスで**Identity Platform**に会員登録し、ログインしてIDトークンを受け取る
    2. 参加者は、IDトークンを付けて、**Cloud Run functions**の関数に申し込む。関数は、トークンを確かめる
    3. 関数は、**Firestore**に、申し込みと残りの枠を、1つのトランザクションで書く。枠は20個に分けておく
    4. Firestoreは、年に1回、名簿を**Cloud Storage**にエクスポートする。**大会の担当者**は、それを受け取る
    5. 関数のインスタンスは最大20まで。すべて東京リージョンに置き、個人のデータは大会の90日後にTTLで消す

### 確かめる

```bash
cd 1-workspace
python check.py CG01-SVLS-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-SVLS-001-D1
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

    **例えが合わないところ：** 本物の札は目に見えますが、データベースでは「トランザクション」という約束で同じことをします。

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

### 2. 使い方から、ドキュメントの置き方を決める

NoSQLでは、先に「どう読むか・どう書くか」（アクセスパターン）を並べ、それに合う置き方を決めます。

| 使い方 | 読み書きするドキュメント |
|---|---|
| 申し込む・自分の申し込みを見る・取り消す | `races/<大会のID>/entries/<会員のuid>` |
| 残り枠を見る・定員を数える | `races/<大会のID>/shards/<種目>-<番号>` |

申し込みのドキュメントIDを会員のuidにすると、「1人1件」をIDそのもので守れます。会員のuidは、ログインのトークンから取り、送られてきた本文の値は使いません。

### 3. トランザクション

Firestoreのトランザクションで、2つの書き込みを1つにまとめます。

| 書き込み | 条件 | 外れたとき |
|---|---|---|
| 申し込みを作る | まだない | もう申し込んでいる |
| 枠の`remaining`を1減らす | `remaining > 0`（まだ空きがある） | その枠は満員。別の枠を試す |

トランザクションの中で読んだドキュメントが、確定する前にほかの人に変えられると、Firestoreは**最初からやり直します**。数えてから書くのではなく、「読んだ値がそのままなら書く」を1回で行うので、割り込みが起きません。

### 4. 同じドキュメントへの集中

1つのドキュメントに「残り2,000」を持たせると、すべての申し込みがそのドキュメントを書き換えます。Firestoreには、決まった上限の数字はありません。ただし、1つのドキュメントを更新できる速さには限りがあり、ドキュメントの説明では負荷試験で確かめるよう勧めています。数え上げの例（分散カウンター）でも、「1つのシャードは1秒に1回くらいの更新」として、ドキュメントを分けています。

そこで、定員を20個の「枠のドキュメント」に分けて持ちます（ハーフなら100人ずつ）。申し込みは、残りのある枠の中からランダムに1つを選びます。合計が定員なので、超えません。実際にどうなるかは、02で試します。

### 5. 読み方で、読み取りの料金が変わる

Firestoreは、読んだドキュメントの数で料金がかかります。枠を20個に分けると、残り枠の表示で困ることが出てきます。

| 残り枠の読み方 | 表示1回の読み取り（2種目） |
|---|---|
| 枠のドキュメントを1つずつ読んで足す | 20 × 2 ＝ 40回 |
| `sum`の集計クエリで、`remaining`の合計だけを受け取る | 2回（1種目で1回） |

料金のページによると、`sum`や`count`などの集計は、読んだインデックスの項目1,000件ごとに1回の読み取りとして数えます（最低1回）。枠が20個なら、種目ごとに1回です。表示はいちばん多いリクエストなので、この違いが月の費用に大きく効きます。

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>アクセスパターン | データをどう読み、どう書くかの一覧。NoSQLのキーは、これから決める |
| <span class="term-star">★</span>集計クエリ | ドキュメントを返さずに、件数や合計だけを返すクエリ（`count`・`sum`・`avg`） |
| <span class="term-star">★</span>取引（トランザクション） | 複数の書き込みを、全部行うか、全部行わないかのどちらかにする仕組み |
| ☆冪等（べきとう） | 同じ操作を何回行っても、1回行ったのと同じ結果になること |
| ☆分散カウンター | 1つの数を、いくつかのドキュメントに分けて持つ作り。書き込みの集中を避ける |

!!! question "考えてみよう　`CG01-SVLS-001-Q1`"

    委託先は「アクセスが想定の10倍だったため」と説明しています。

    - 定員を超えたことについて、この説明は正しいですか。サーバーを10倍にしていたら、超えなかったでしょうか。
    - 同じ`last_year.md`のコードのまま、定員を超えないようにする方法を、データベースの機能で2つ挙げてください。

## 自分で書いてみよう　`CG01-SVLS-001-H1`

**作るファイル：** `gcp/04-svls/01-requirements/design.yml`

<!-- design:gcp/04-svls/01-requirements/design.yml -->
**`design.yml`の設計**

1. `platform`：`api`・`compute`・`data`・`auth`、`reason`、`rejected`。
2. `access_patterns`：`id`・`name`・`docs`を4つ以上。
3. `documents`：
    - `entry`と`shard`の`path`と`fields`
    - `ttl_field`・`point_in_time_recovery`
4. `entry_write`：
    - `method`（`firestore_transaction`）・`conditions`（`entry`と`shard`）・`shard_pick`・`user_id_from`
    - `idempotency`（同じ種目のやり直し、別の種目）・`conflict_retry`
5. `counter`：`design`・`shards_per_category`・`reason`・`remaining_read_by`。
6. `auth`・`throttling`（`max_instances`・`concurrency`）・`personal_data`・`cost`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SVLS-001-H1
```

## 自分で書いてみよう　`CG01-SVLS-001-H2`

**作るファイル：** `gcp/04-svls/01-requirements/estimate.yml`

<!-- design:gcp/04-svls/01-requirements/estimate.yml -->
**`estimate.yml`の設計**

1. `assumptions`：
    - 月の利用者15,000人、APIのリクエスト60万回（そのうち残り枠の表示56万回）
    - 申し込みの試み2万回。関数は1 vCPU・0.5GiB・平均60ミリ秒。2種目 × 20枠
2. `firestore`：
    - `reads_per_slot_view_naive`・`reads_per_slot_view_sum`・`reads_per_entry`・`writes_per_entry`
    - `monthly_reads_naive`・`monthly_reads_sum`・`monthly_writes`
3. `cost_usd`：`cloud_run`・`identity_platform`・`firestore_naive`・`firestore_sum`。
4. `total_jpy`：`naive`・`with_sum`。`choice`。
    - 1日ごとの無料枠（読み取り5万回）は、受付の初日に集中するので、計算に入れない
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SVLS-001-H2
```

!!! question "考えてみよう　`CG01-SVLS-001-Q2`"

    見積もりでは、APIのリクエストの多くが「残り枠の表示」の再読み込みです。

    - 残り枠の表示を、毎回関数とFirestoreで数えずに済ませる方法を挙げてください（R8：数秒遅れてもよい）。
    - その方法で、費用と、Firestoreへの負荷はどう変わりますか。何か困ることはありますか。

## Claudeと答え合わせしよう

```text
CG01-SVLS-001-H1
design.yml を見て、定員を超えたり二重に申し込めたりする抜け道が残っていないか、確かめてください。
```

!!! essential "ここが大事"

    - 「数えてから書く」は、集中すると必ず割り込まれる。トランザクションで、1回で行う
    - 置き方は使い方から決める。1人1件は、ドキュメントIDそのもので守れる
    - 会員のIDは、トークンから取る。本文の値は信じない
    - 書き込みの集中は枠を分けて避け、分けたぶん増える読み取りは集計で減らす

!!! next "次のレベル"

    次のレッスンでは、この設計で、Cloud Run functions・Firestore・Identity Platformを作ります。枠の数を変えて負荷試験をし、分ける効き目を確かめます。
