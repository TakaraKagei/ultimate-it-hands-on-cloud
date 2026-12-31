---
id: CG01-SVLS-002
title: Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform
level: クラウド
area: サーバーレスのAPI
required: true
time_min: 240
cost: ほぼ0円（Cloud Run・Firestore・Identity Platformの無料枠の中）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Deploy functions（Cloud Run functions）"
    url: "https://cloud.google.com/run/docs/deploy-functions"
  - title: "Transactions and batched writes（Firestore）"
    url: "https://cloud.google.com/firestore/native/docs/manage-data/transactions"
  - title: "Distributed counters（Firestore）"
    url: "https://cloud.google.com/firestore/docs/solutions/counters"
  - title: "Summarize data with aggregation queries（Firestore）"
    url: "https://docs.cloud.google.com/firestore/native/docs/query-data/aggregation-queries"
  - title: "Manage data retention with TTL policies（Firestore）"
    url: "https://cloud.google.com/firestore/native/docs/ttl"
  - title: "Verify ID tokens（Firebase Admin SDK）"
    url: "https://firebase.google.com/docs/auth/admin/verify-id-tokens"
  - title: "Identity Platform pricing"
    url: "https://cloud.google.com/identity-platform/pricing"
---

# Google Cloudで作る：Cloud Run functions・Firestore・Identity Platform

## このページでできるようになること

- Firestoreのトランザクションで、定員と二重申し込みを守る関数を書ける
- 定員を「枠」に分けて持つ設計を、本物の負荷試験で、1つのドキュメントの場合と比べられる
- Identity PlatformのIDトークンを、関数の中で確かめられる
- 複合インデックスやTTLのポリシーなど、Firestoreの設定をデプロイの手順に入れられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/04-svls/02-api/src/main.py`・`requirements.txt` | 自分で作る（`CG01-SVLS-002-H1`） |
| `gcp/04-svls/02-api/seed.py`・`deploy.sh` | 自分で作る（`CG01-SVLS-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。Cloud Runは月200万リクエストまで、Firestoreは1日5万回の読み取り・2万回の書き込みまで、Identity Platformはメールのログインで月5万人まで無料 |
| かかる時間 | `deploy.sh`は約1分。ただし、はじめての複合インデックスの作成に約7分かかる |
| 作るもの | サービスアカウント、TTLのポリシー、複合インデックス、Cloud Run functionsの関数、Firestoreの枠のドキュメント |
| 気をつけること | Identity Platformを有効にすると、ブラウザ用のAPIキーと`firebase-adminsdk-...`のサービスアカウントが自動で作られる |

```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com \
  firestore.googleapis.com identitytoolkit.googleapis.com
```

Identity Platformは、コンソールの「Identity Platform」で有効にし、「プロバイダを追加」から「メール / パスワード」を選びます。00章で入れたClaude in Chromeに、画面を見ながら案内してもらってもかまいません。

!!! mydiagram "今回作るアーキテクチャ"

    04章の最初のレッスンで描いた自分の構成図（`gcp/04-svls/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（Identity Platform・Cloud Run functions・Firestore）です
    - 図の「トランザクションで書く」矢印で、どのドキュメントを書くかを書きこもう

## 案件の場面

!!! case "設計どおりに、Firestoreで作る"

    **お客さま 宮内さん：** 設計はわかりました。本当に、1人も超えずに受けられるんですか。
    **先輩 真壁さん：** 作って、わざと集中させて確かめます。Firestoreは、1つのドキュメントに毎秒何十件も書き込みが集まる作りは苦手です。枠を分けると何が変わるかも、数字で見せます。

## まずイメージをつかもう

!!! analogy "例えると"

    定員を枠に分けるのは、**受付の窓口を20個に増やす**ことです。

    - 窓口が1つだと、全員が同じ列に並び、順番待ちで時間切れになる人が出る
    - 窓口を20個にし、それぞれに「この窓口は15人まで」と決めると、合計は300人のまま、並ぶ列は短くなる
    - 空いている窓口を、ランダムに選んで並ぶ

    **例えが合わないところ：** 本物の窓口なら空いているところが目で見えますが、ここでは「空きのある枠」を問い合わせてから並びます。並んだときに埋まっていたら、別の枠を選び直します。

```mermaid
flowchart LR
  U["申し込む人"] -->|"ID トークン"| F["Cloud Run functions<br>verify_id_token"]
  F -->|"remaining > 0 の枠を探す"| Q[("shards<br>half-00 … half-19")]
  F -->|"トランザクション<br>枠を読む・申し込みを読む<br>枠 −1・申し込みを作る"| T[("Firestore")]
  V["だれでも"] -->|"GET /slots"| F
  F -->|"sum(remaining)"| Q
```

## 仕組みを知ろう

### 1. Firestoreのトランザクション

`@firestore.transactional`を付けた関数の中で、`get(transaction=tx)`で読み、`tx.update`・`tx.create`で書きます。ほかのトランザクションとぶつかると、ライブラリが自動でやり直します（既定で5回まで）。5回でも確定できないと`ValueError: Failed to commit transaction in 5 attempts.`になるので、503にして、送り直してもらいます。

### 2. 枠のドキュメント

`races/2027/shards/half-00`〜`half-19`に、`{category, capacity, remaining}`を持たせます。`seed.py`は、定員を20個にできるだけ同じ数ずつ分けます（合計は必ず定員）。申し込みには、どの枠を使ったかを残し、取り消しのときにその枠を1増やします。

### 3. 残り枠は集計クエリで

`sum("remaining")`の集計クエリは、ドキュメントを全部読むより安く済みます（料金は、読んだインデックスの項目1,000件ごとに1回の読み取り）。ドキュメントを20個読むと、毎回20回分の読み取りの料金がかかります。

### 4. 複合インデックス

「`category`が同じ」かつ「`remaining > 0`」のように、2つの項目で絞るには、複合インデックスが要ります。ないと、`FAILED_PRECONDITION: The query requires an index`になります。作成には数分かかるので、デプロイの手順に入れておきます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>Cloud Run functions | 関数のソースコードを渡すと、Cloud Runのサービスとして動かしてくれる仕組み |
| <span class="term-star">★</span>Identity Platform | Googleの会員登録・ログインのサービス。Firebase Authenticationと同じ仕組み |
| ☆複合インデックス | 2つ以上の項目を組み合わせた索引。Firestoreでは、組み合わせの絞り込みに要る |
| ☆TTLのポリシー（Firestore） | 決めた項目の時刻を過ぎたドキュメントを、自動で消す設定 |

!!! question "考えてみよう　`CG01-SVLS-002-Q1`"

    この設計では、関数の中で`verify_id_token`を呼んで、トークンを確かめています。

    - この違いで、偽のトークンが大量に送られてきたとき、何が変わりますか（費用と、ほかの利用者への影響）。
    - 関数の前で確かめるには、Google Cloudでは何を使えばよいですか。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`src/main.py`に、マラソン大会の申し込みを受け付ける関数（Cloud Run functions）を書きます。データはFirestoreに置きます。

- `entry`：リクエストを受け取り、ルートで`apply`・`cancel`・`slots`に分ける。ログインが要るルートでは、トークンを確かめる
- `apply`：残りのある枠を探し、トランザクションで申し込みを作って、枠の残りを1つ減らす
- `cancel`：トランザクションで申し込みを消し、枠の残りを1つ増やす
- `slots`：種目ごとの残りを返す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | クライアントと、ドキュメントの場所 | ファイルの最初で、Firestoreのクライアントと大会のドキュメントの場所を作る |
| 2 | 条件で探すクエリと、数を増やす印 | `apply`で残りのある枠を探し、枠の残りを1つ減らす |
| 3 | 通信する操作 | `apply`・`cancel`・`slots`で、読む・書く・集計する |
| 4 | トランザクション | `apply`の`claim`と、`cancel` |
| 5 | エラーの種類 | `apply`で、もう申し込んでいたら409、ぶつかったら503にする |
| 6 | リクエストを受け取る | `entry` |

この講座で初めて、PythonからGoogle Cloudを操作します。Firestoreのライブラリは`google-cloud-firestore`です（00章で入れた仮想環境に入っています）。書く前に、サーバーにつながなくても動く部分を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. クライアントと、ドキュメントの場所

**目的：** `main.py`は、Firestoreのクライアントと、大会のドキュメントの場所を、最初に1回だけ作ります。サーバーへつながずに試せるように、鍵なしでクライアントを作ります。

`firestore.Client()`で、Firestoreを操作する**クライアント**を作ります。本番では、引数なしで、Cloud Runの鍵とプロジェクトを自動で使います。ここでは、つながずに試すため、`AnonymousCredentials`（鍵なし）と、練習用の名前を渡します。

`db.collection("名前")`でコレクション、`.document("ID")`でドキュメントの**場所**（参照）を作ります。場所を作るだけでは、通信しません。

```python title="一般形"
db = firestore.Client()
場所 = db.collection("コレクション名").document("ID")   # ドキュメントの場所（まだ通信しない）
場所.collection("コレクション名").document("ID")       # ドキュメントの下のコレクション
```

```pycon
>>> from google.auth.credentials import AnonymousCredentials
>>> from google.cloud import firestore
>>> db = firestore.Client(project="demo-uitho", credentials=AnonymousCredentials())
>>> race = db.collection("races").document("2027")
>>> race.path
'races/2027'
>>> shard = race.collection("shards").document("half-03")
>>> shard.path
'races/2027/shards/half-03'
>>> shard.id
'half-03'
```

ドキュメントの下に、さらにコレクションを作れます（`races/2027/shards/half-03`）。

### 2. 条件で探すクエリと、数を増やす印

**目的：** 申し込みが集中しても1つの数を取り合わないように、定員はいくつかの枠に分けてあります。`apply`は、残りのある枠を探し、その残りを、読まずにサーバーの側で1つ減らします。

`.where(filter=FieldFilter("項目", "比べ方", 値))`で、条件に合うドキュメントを探す**クエリ**を作ります。`.where`をつなげると、両方の条件になります。`firestore.Increment(-1)`は、「今の値から1減らす」という印です。読まずに、サーバーの側で数を変えられます。

```python title="一般形"
クエリ = db.collection("名前").where(filter=FieldFilter("項目", "比べ方", 値))   # 条件に合うものを探す
場所.update({"項目": firestore.Increment(数)})   # 読まずに、サーバーの側で数を足す（減らすときは負の数）
```

```pycon
>>> from google.cloud.firestore_v1.base_query import FieldFilter
>>> q = race.collection("shards").where(filter=FieldFilter("category", "==", "half")).where(filter=FieldFilter("remaining", ">", 0))
>>> type(q).__name__
'Query'
>>> type(firestore.Increment(-1)).__name__
'Increment'
```

### 3. 通信する操作

**目的：** `apply`などが使う、読む・書く・集計するの操作は、サーバーにつながないと試せません。どの書き方で何ができるかを、表で見ておきます。

ここから先は、サーバーに通信する操作です。手元では試せないので、表で確かめます（使い方は、このあと本物で確かめます）。

| 書き方 | すること | 返すもの |
|---|---|---|
| `場所.get()` | ドキュメントを読む | スナップショット。`.exists`（あるか）、`.to_dict()`（中身の辞書）、`.get("項目")`（1つの項目）、`.id` |
| `クエリ.stream()` | 条件に合うドキュメントを、1つずつ読む | スナップショットを1つずつ（`for`で回す） |
| `場所.set(辞書)` | ドキュメントを書く（あれば上書き） | |
| `場所.create(辞書)` | ドキュメントを作る（**あれば失敗**） | |
| `場所.update({"項目": 値})` | 一部の項目だけを変える | |
| `場所.delete()` | ドキュメントを消す | |
| `aggregation.AggregationQuery(クエリ).sum("項目", alias="名前").get()` | 条件に合うドキュメントの、項目の合計を数える（中身は読まない） | 結果のリスト。`[0][0].value`が合計 |
| `batch = db.batch()`、`batch.create(場所, 辞書)`、`batch.commit()` | いくつもの書きこみをまとめて、`commit()`で一度に送る（全部が書かれるか、1つも書かれないか） | |

`aggregation`は、`FieldFilter`と同じく、`firestore_v1`の中にあります。`from google.cloud.firestore_v1 import aggregation`で読み込みます。

### 4. トランザクション

**目的：** 申し込みを作ったのに枠の残りを減らせないと、数が合わなくなります。`claim`と`cancel`は、読んでから書くまでを、1つのトランザクションにします。

`@firestore.transactional`を付けた関数は、1つ目の引数にトランザクション（`tx`）を受け取ります。中では、読むときに`場所.get(transaction=tx)`、書くときに`tx.update(場所, 辞書)`・`tx.create(場所, 辞書)`・`tx.delete(場所)`を使います。呼ぶときは`関数(db.transaction(), ほかの引数)`です。読んでから書くまでの間に、ほかの人が同じドキュメントを書きかえたら、ライブラリが関数を最初からやり直します。

```python
@firestore.transactional
def take(tx, shard_ref):
    snap = shard_ref.get(transaction=tx)                         # 読む
    if snap.get("remaining") <= 0:
        return False
    tx.update(shard_ref, {"remaining": firestore.Increment(-1)})  # 書く
    return True

ok = take(db.transaction(), shard)
```

### 5. エラーの種類

**目的：** `apply`は、同じ会員がもう申し込んでいたときと、ほかの人とぶつかったときを、エラーの種類で見分けて、ちがう答えを返します。

Google Cloudのライブラリのエラーは、`google.api_core.exceptions`にまとまっています。たとえば、すでにある（`create`の失敗）は`AlreadyExists`、取り消された（トランザクションがぶつかった）は`Aborted`です。どちらも`GoogleAPICallError`の仲間で、`.code`にHTTPの状態コードが入ります（どちらも409です）。

```python title="一般形"
from google.api_core import exceptions as gexc
gexc.AlreadyExists("説明")    # すでにある（create の失敗）
gexc.Aborted("説明")          # 取り消された（トランザクションがぶつかった）
エラー.code                    # HTTP のステータスの番号
```

```pycon
>>> from google.api_core import exceptions as gexc
>>> issubclass(gexc.AlreadyExists, gexc.GoogleAPICallError)
True
>>> gexc.AlreadyExists("すでにあります").code
<HTTPStatus.CONFLICT: 409>
>>> gexc.Aborted("取り消されました").code
<HTTPStatus.CONFLICT: 409>
```

### 6. リクエストを受け取る

**目的：** `entry`は、HTTPのリクエストから、メソッド・パス・見出し・本文を読んで、どの処理をするかを決めます。

`@functions_framework.http`を付けた関数は、HTTPのリクエスト（`request`）を受け取ります。`request.method`はメソッド、`request.path`はパスです。`request.headers.get("Authorization", "")`は見出しの値です。`request.get_json(silent=True)`は、本文のJSONを辞書にしたものです。`silent=True`は、JSONでないときも、エラーにせず`None`を返す指定です。

`auth.verify_id_token(トークン)`（`firebase_admin`）は、Identity PlatformのIDトークンの署名と期限を確かめ、中身の辞書を返します。会員のIDは、その`["uid"]`です。

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CG01-SVLS-002-H1`

**作るファイル：** `gcp/04-svls/02-api/src/main.py`と`requirements.txt`

<!-- design:gcp/04-svls/02-api/src/main.py -->
**`main.py`の設計**

1. 読み込み時に1回だけ作る：
    - `firebase_admin.initialize_app()`と`db = firestore.Client()`
    - `race = db.collection("races").document(RACE_ID)`
2. `@functions_framework.http def entry(request)`：
    - `f"{request.method} {request.path}"`でルートを分ける
    - ルートは`GET /slots`・`POST /entries`・`GET /entries/me`・`DELETE /entries/me`
    - ログインが要るルートは、`Authorization: Bearer`のトークンを`auth.verify_id_token`で確かめ、`uid`を使う
3. `apply`：
    - 入力を確かめる：`category`は`half`か`10k`、`name`は1〜50文字、`birthday`は日付で大会の日に16〜100歳、`emergency`は電話番号の形
    - `remaining > 0`の枠を探し、ランダムに1つ選ぶ。`claim`（トランザクション）で、申し込みを読む → あれば200か409 → 枠を読む → 0なら別の枠で → 枠を`Increment(-1)`、申し込みを`create`
    - 数回試しても入れなければ、409「定員に達しました」
4. `cancel`：トランザクションで、申し込みを読み、消して、その枠を`Increment(1)`。
5. `slots`：種目ごとに`sum("remaining")`の集計クエリ。
6. `Aborted`などと、確定できなかったときの`ValueError`は503。ログに個人情報を出さない。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SVLS-002-H1
```

## 自分で書いてみよう　`CG01-SVLS-002-H2`

**作るファイル：** `gcp/04-svls/02-api/seed.py`と`deploy.sh`

<!-- design:gcp/04-svls/02-api/deploy.sh -->
**`seed.py`と`deploy.sh`の設計**

1. `seed.py`：
    - `plan(capacity, shards)`：定員を`shards`個に分ける（合計は定員、大きさの差は1まで）
    - `python seed.py half=2000 10k=1000`で、枠のドキュメントを作る。すでにあれば作らない
2. `deploy.sh`（`set -euo pipefail`、`gcloud`を`--project`と`--quiet`付きの関数で包む）：
    - 専用のサービスアカウントと`roles/datastore.user`
    - `entries`の`expires_at`にTTLのポリシー
    - `shards`に、`category`と`remaining`の複合インデックス（なければ作る）
    - `gcloud run deploy --source src --function entry --base-image python313`
    - `--max-instances 20`、`--allow-unauthenticated`、ラベル
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SVLS-002-H2
cd gcp/04-svls/02-api
gcloud auth application-default login     # seed.py が使う
PROJECT_ID=自分のプロジェクトID bash deploy.sh
SHARDS=5 python seed.py half=5 10k=3
```

### 確かめる

実際に動かした結果です。

**つまずき：残り枠のAPIが500になった**

はじめは、複合インデックスを作る手順がありませんでした。ログには次のように出ていました。

```text
google.api_core.exceptions.FailedPrecondition: 400 The query requires an index. You can create it here: https://console.firebase.google.com/...
```

インデックスを作るのに6分43秒かかり、その後は200になりました。

`deploy.sh`の「インデックスがあるか」の確かめ方も、2回直しました。はじめは、あるのに「ない」と判断していました。そのため作ろうとして`ALREADY_EXISTS`になり、`set -e`で手順が止まりました。原因は、`--format 'value(name)'`の出力です。`.../collectionGroups/shards/indexes/ID`ではなく、末尾のIDだけを返していました。

**動作の確認**（定員：ハーフ5・10km 3）

| 試したこと | 結果 |
|---|---|
| トークンなし・でたらめなトークン | どちらも401 |
| 会員Aがハーフに申し込む → もう一度 → 10kに | 201 → 200（`already`）→ 409 |
| 残り4枠に、30人が同時に申し込む | 201が4件、409（定員）が26件。0.45秒で全部返った |
| 取り消す → もう一度取り消す | 200 → 404。残り枠は1つ戻った |

503（混雑）は出ませんでした。Cloud Runは、1つのインスタンスで40件まで同時に受け付け、足りなければインスタンスを増やすからです。

**枠を分けると、何が変わるか**

定員300（ハーフ）に、600人が申し込む負荷試験をしました。2割の人は、ボタンを2回押します。毎秒150件の速さで送りました。同じコードで、枠の数だけを変えています。

| 枠の数 | 201（受付） | 503（混雑） | 受付を終えたときの残り | 応答（95%の人） |
|---|---|---|---|---|
| 1（1つのドキュメント） | 136 | 571 | **164枠が残った** | 4.42秒 |
| 20 | 300 | 38 | 0 | 1.06秒 |

1つのドキュメントでは、トランザクションがぶつかり続けて、大半が503になりました。空きがあるのに、申し込めなかった人が大勢いたことになります。どちらの場合も、**定員を超えたことは一度もありません**でした。正しさはトランザクションが守り、速さと「申し込める人の数」は設計で決まります。

!!! question "考えてみよう　`CG01-SVLS-002-Q2`"

    枠を20個にしても、503（混雑）が38件ありました。

    - 503になった人には、何が起きていますか。そのまま送り直すと、どうなりますか。
    - 503をもっと減らすには、どんな方法がありますか。それぞれ、何と引き換えになりますか。

## Claudeと答え合わせしよう

```text
CG01-SVLS-002-H1
main.py を見て、トランザクションの外で決めたことを、中で確かめずに使っているところがないか確かめてください。
```

!!! essential "ここが大事"

    - 正しさ（定員を超えない）はトランザクションで守る。速さは、書き込みを分ける設計で決まる
    - 同じ要件でも、データベースの得意・不得意で設計が変わる。負荷試験で確かめる
    - 複合インデックスやTTLも「インフラ」。手順に入れて、何度動かしても同じになるようにする

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `The query requires an index` | `shards`の複合インデックス。作成中（`CREATING`）なら数分待つ |
| `ValueError: Failed to commit transaction in 5 attempts.` | ぶつかりすぎ。枠の数を増やす。ライブラリの例外を503にする |
| トークンを付けても401 | IDトークンか。プロジェクトが合っているか（`aud`がプロジェクトのID） |
| APIキーが消せない（`APIKEYS_DELETE_INCOMPATIBLE_WITH_USAGE`） | 7日以内に使われたキーは、守りのために消せない。`--no-check-existing-usage`を付けて消す |

## 片付け

```bash title="一般形"
gcloud firestore indexes composite list   # 複合インデックスの一覧
gcloud firestore fields ttls update 項目 --collection-group 名前 --disable-ttl   # TTL の設定を外す
```

```bash
gcloud run services delete uitho-entry --region asia-northeast1
gcloud projects remove-iam-policy-binding $PROJECT_ID --role roles/datastore.user --condition None \
  --member serviceAccount:uitho-entry-fn@$PROJECT_ID.iam.gserviceaccount.com
gcloud iam service-accounts delete uitho-entry-fn@$PROJECT_ID.iam.gserviceaccount.com
gcloud firestore indexes composite list        # ID を確かめて delete
gcloud firestore fields ttls update expires_at --collection-group entries --disable-ttl
gcloud artifacts repositories delete cloud-run-source-deploy --location asia-northeast1
gcloud storage rm -r gs://run-sources-$PROJECT_ID-asia-northeast1
```

`--source`でデプロイすると、Artifact Registryの`cloud-run-source-deploy`と、`run-sources-...`のバケットが自動で作られます。Firestoreの`races`のドキュメントと、試験の会員（Identity Platformのユーザー）も消します。試験に使ったAPIキーは、`--no-check-existing-usage`を付けて消しました。

!!! next "次のレッスン"

    次のレッスンでは、両方のクラウドで、集中と制限にどう備えるかを、負荷試験の数字をもとに考えます。
