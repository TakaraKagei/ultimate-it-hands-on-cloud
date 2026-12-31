---
id: CA01-CAP-002
title: 構成を作る：40件を超えない予約APIを、Lambda・DynamoDB・Terraformで
level: クラウド
area: 総合プロジェクト
required: true
time_min: 180
cost: 約1円（HTTP API・Lambda・DynamoDBを数十回。CloudWatchのアラーム4つを1時間ほど）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Amazon DynamoDB Transactions"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html"
  - title: "Reserved words in DynamoDB"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ReservedWords.html"
  - title: "Working with AWS Lambda proxy integrations for HTTP APIs（payload format 2.0）"
    url: "https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-develop-integrations-lambda.html"
  - title: "Throttle requests to your HTTP APIs"
    url: "https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html"
  - title: "Point-in-time recovery for DynamoDB"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/PointInTimeRecovery.html"
---

# 構成を作る：40件を超えない予約APIを、Lambda・DynamoDB・Terraformで

## このページでできるようになること

- 「枠の数が40未満のときだけ書く」を、DynamoDBのトランザクションで作れる
- 混んで書き込みがぶつかったとき、やり直すか、503で送り直してもらうかを決められる
- API・関数・表・ログ・アラームを、Terraformでまとめて作れる
- 作ったAPIを、正しいときと間違ったときの両方で確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/16-cap/02-build/ops/seed_slots.py` | 最初からある（翌週の枠を入れるスクリプト） |
| `aws/16-cap/02-build/src/app.py` | 自分で作る（`CA01-CAP-002-H1`） |
| `aws/16-cap/02-build/infra/` | 自分で作る（`CA01-CAP-002-H2`） |

!!! mydiagram "今回作るアーキテクチャ"

    16章の最初のレッスンで描いた自分の構成図（`aws/16-cap/01-proposal/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（API Gateway・Lambda・DynamoDB・ログ・アラーム）を、Terraform で
    - 図の「条件付きで書く」矢印で、どの2つの項目を、どの条件で書くかを書きこもう

## 案件の場面

!!! case "41件目を、どう止めるか"

    **森さん：** 9時ちょうどに、何百人も同時に押しますよね。本当に40件で止まりますか。
    **真壁さん：** 「数えてから書く」を2回に分けると、その間に別の人が書いて41件になる。数えることと書くことを、1回の操作にしよう。
    **真壁さん：** 表の書き込みに条件を付ける。「いまの数が40未満なら、1つ増やして予約を書く」。条件が合わなければ、何も書かれない。

## まずイメージをつかもう

!!! analogy "例えると"

    条件付きの書き込みは、**整理券の機械**に似ています。

    - ボタンを押すと、券が残っていれば1枚出て、残りが1つ減る（予約と、数を増やすことが一緒）
    - 残りが0なら、ボタンを押しても何も出ない（409）
    - 2人が同時に押しても、機械が順番に処理する

    **例えが合わないところ：** DynamoDBは、同時に来た書き込みを待たせずに断ることがあります（TransactionConflict）。そのときは、少し待ってから押し直します。

```mermaid
flowchart LR
  C["市民の画面"] --> API["API Gateway<br>HTTP API<br>毎秒50件まで"]
  API --> FN["Lambda<br>app.py"]
  FN -->|"トランザクション<br>reserved < capacity"| DB[("DynamoDB<br>枠と予約")]
  FN --> LOG["CloudWatch Logs<br>365日"]
  API --> AL["アラーム4つ"]
  FN --> AL
```

## 仕組みを知ろう

### 1. 表の形

1つの表に、枠の項目と予約の項目を入れます。

| 項目 | pk | sk | ほかの属性 |
|---|---|---|---|
| 枠 | `SLOT#2028-04-03` | `AREA#north` | `capacity`（40）・`reserved` |
| 予約 | `RES#R3F2A…` | `RES` | `date`・`area`・`items`・`status`・`code_hash`・`created_at` |

空きを見るときは、`pk = SLOT#<日付>`で1回のクエリにすると、5地区がまとめて取れます。

### 2. 予約のトランザクション

`TransactWriteItems`で、2つを1回に書きます。どちらかの条件が合わなければ、どちらも書かれません。

| 部分 | すること | 条件 |
|---|---|---|
| Update（枠） | `reserved`を1増やす | `attribute_exists(pk) AND reserved < #cap` |
| Put（予約） | 予約の項目を書く | `attribute_not_exists(pk)` |

!!! warning "capacity は予約語"

    最初に試すと、500が返りました。ログには`Attribute name is a reserved keyword; reserved keyword: capacity`とありました。`capacity`はDynamoDBの予約語です。条件では`#cap`と書き、`ExpressionAttributeNames`で`capacity`に結びつけます。

断られた理由は、`CancellationReasons`で分かります。

| 理由 | 意味 | 返すもの |
|---|---|---|
| `ConditionalCheckFailed`で、枠の項目がある | 満杯 | 409 |
| `ConditionalCheckFailed`で、枠の項目がない | その日・地区は受け付けていない | 409 |
| `TransactionConflict` | 同じ枠に、別の書き込みが同時に来た | 少し待ってやり直す。続いたら503 |

`ReturnValuesOnConditionCheckFailure: ALL_OLD`を付けると、断られたときの項目が返り、満杯と受け付けていないを分けられます。

### 3. 混んだときのやり直し

同じ枠に同時に書くと、`TransactionConflict`が起きます。レッスン03の試験で、実際に起きました。

- 待つ時間は、0〜0.05×2^回数秒のどこかを乱数で決める（同時にやり直してまたぶつからないように）
- 書く前に、枠を強い整合性で読む。いっぱいなら書かずに409を返す
- 8回やり直しても通らなければ、503を返す。利用者は送り直せる

### 4. 費用といたずらへの備え

| 設定 | 値 | 理由 |
|---|---|---|
| ステージの絞り | 毎秒50件・瞬間100件 | 山の毎秒20件より大きく、いたずらで費用が増えすぎない |
| 表の課金 | オンデマンド | 月曜の山だけ大きい。ふだんはほぼ0円 |
| ログの保存 | 365日 | RFPの「記録を1年」 |
| 予約の同時実行 | 付けない | アカウントの上限が10しかない。分けると、ほかの関数の分がなくなる |

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆条件付きの書き込み | 条件が合うときだけ書く。合わなければ何も変わらない |
| ☆トランザクション | 複数の書き込みを、全部するか、全部しないかにまとめたもの |
| ☆予約語 | データベースが特別な意味で使う言葉。そのままでは名前に使えない |
| ☆指数バックオフ | やり直すたびに、待つ時間を長くするやり方 |

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`src/app.py`に、ごみの回収の予約を受け付けるAPIを書きます。

- `new_ids`：受付番号と、取り消しの番号を作る
- `route`：メソッドとパスで、枠を見る・予約する・取り消すに分ける
- `DynamoStore`：DynamoDBに予約を書き、枠の数を一緒に変える。ぶつかったら、少し待ってやり直す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 予約番号と、待ち時間のばらつき | `new_ids`で番号を作り、`DynamoStore`でやり直す前の待ち時間を決める |

書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 予約番号と、待ち時間のばらつき

**目的：** 取り消しの番号は、ほかの人に当てられると、勝手に予約を取り消されてしまいます。`new_ids`は、推測されにくい乱数で番号を作ります。また、`DynamoStore`は、ぶつかった人たちが同時にやり直さないように、待ち時間をばらつかせます。

`secrets`は、推測されにくい乱数を作る標準ライブラリです（`random`は、パスワードや番号には使いません）。`secrets.token_hex(5)`は、5バイトの乱数を、16進数の10文字にします。`secrets.token_urlsafe(9)`は、URLで使える12文字を作ります。`.upper()`は、文字列の英字を大文字にします。

`random.uniform(最小, 最大)`は、最小以上・最大以下の小数です。やり直す前に待つ時間を、`random.uniform(0, 上限)`でばらつかせると、ぶつかった人たちが同時にやり直して、また同時にぶつかるのを防げます。

```python title="一般形"
secrets.token_hex(バイト数)   # 推測できない、16進数の文字（バイト数の2倍の長さ）
```

```pycon
>>> import secrets, random
>>> code = "R" + secrets.token_hex(5).upper()
>>> len(code), code[0]
(11, 'R')
>>> len(secrets.token_urlsafe(9))
12
>>> "abc-12".upper()
'ABC-12'
>>> random.seed(1)
>>> [round(random.uniform(0, 0.05 * 2 ** a), 3) for a in range(4)]
[0.007, 0.085, 0.153, 0.102]
```

`0.05 * 2 ** a`は、やり直すたびに上限が2倍になる（0.05、0.1、0.2、0.4秒）待ち方です。

試し終わったら、`exit()`で対話モードを終わります。

## 予約のプログラム　`CA01-CAP-002-H1`

**作るファイル：** `aws/16-cap/02-build/src/app.py`

<!-- design:aws/16-cap/02-build/src/app.py -->
**`app.py`の設計**

1. どのクラウドでも同じところ（`route`まで）と、DynamoDBに保存するところ（`DynamoStore`）に分ける。
2. `validate(body)`：`date`は日付、`area`は5地区、`items`は1〜5の整数（`True`はだめ）。よければ`None`、だめなら理由。
3. `new_ids()`：受付番号（`R`と10桁の16進）と、取り消しの番号（推測できない乱数）。`code_hash(code)`：sha256。
4. `route(method, path, query, body, store)`：`(状態コード, 返す辞書)`を返す。
    - `GET /slots`：日付がおかしければ400
    - `POST /reservations`：201で受付番号と取り消しの番号。満杯と受け付けていないは409、混んでいるときは503
    - `GET /reservations/{id}`：見せるのは`id`・`date`・`area`・`items`・`status`だけ。ないときは404
    - `DELETE /reservations/{id}`：番号が違えば403、取り消し済みは409、できたら200
    - ないルートは404
5. 名前や取り消しの番号そのものは保存しない。
6. `DynamoStore`：`slots`・`reserve`・`get`・`cancel`。予約と取り消しはトランザクションで、枠の数を一緒に変える。
7. `handler(event, context)`：ペイロード2.0のメソッド・パス・クエリ・本文（base64のこともある）を読み、JSONで返す。1行のJSONでログを書く。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-CAP-002-H1
```

チェックは、motoという「偽物のAWS」の上で動かします。本物のAWSは使いません。

## 構成のコード　`CA01-CAP-002-H2`

**作るファイル：** `aws/16-cap/02-build/infra/`の中

<!-- design:aws/16-cap/02-build/infra/ -->
**`infra/`の設計**

1. 3つのファイルで、使う道具と置き場所を決める。
    - `versions.tf`：aws ~> 6、archive
    - `providers.tf`：`default_tags`で`project`・`lesson`・`system`
    - `backend.tf`：S3。キーは`16-cap/aws.tfstate`
2. `variables.tf`：`name`・`throttle_rate`・`throttle_burst`・`log_retention_days`（365）。
3. `data.tf`：表。オンデマンド・PITR・暗号化。
4. `lambda.tf`：`src/app.py`をzipにする。ロググループ（365日）、関数専用のロール（この表とこのロググループだけ）、Python 3.13・arm64・256MB、環境変数`TABLE`。
5. `api.tf`：HTTP API、ルート4つ（`for_each`）、ステージの絞りとアクセスログ、Lambdaを呼ぶ許可。
6. `monitor.tf`：SNSのトピックと、アラーム4つ（5xx・p95が1秒・関数の誤り・絞られた数）。どれも`alarm_actions`でトピックへ。
7. `outputs.tf`：`api_url`・`table`・`function`・`alarm_topic`。
<!-- /design -->

```bash
python check.py CA01-CAP-002-H2
```

## 使って確かめよう：作って、呼んでみる

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/16-cap/02-build/infra
SB=$(aws s3 ls | awk '{print $3}' | grep uitho-tfstate)
terraform init -backend-config="bucket=$SB"
terraform apply
```

```text
Apply complete! Resources: 19 added, 0 changed, 0 destroyed.
```

19個が、26秒でできました。枠を入れます。2回目は、すでにある枠を上書きしません。

```bash
U=$(terraform output -raw api_url)
python ../ops/seed_slots.py --table $(terraform output -raw table) --start 2028-04-03
python ../ops/seed_slots.py --table $(terraform output -raw table) --start 2028-04-03
```

```text
枠を 25 個入れました（5日 × 5地区のうち）
枠を 0 個入れました（5日 × 5地区のうち）
```

正しいときと、間違ったときを試します。

```bash
curl -s "$U/slots?date=2028-04-03"
R=$(curl -s -X POST "$U/reservations" -H 'content-type: application/json' \
  -d '{"date":"2028-04-03","area":"north","items":2}'); echo $R
ID=$(echo $R | python -c "import sys,json;print(json.load(sys.stdin)['id'])")
CODE=$(echo $R | python -c "import sys,json;print(json.load(sys.stdin)['cancel_code'])")
curl -s -X DELETE "$U/reservations/$ID" -d '{"cancel_code":"wrong"}' -w " %{http_code}\n"
curl -s -X DELETE "$U/reservations/$ID" -d "{\"cancel_code\":\"$CODE\"}" -w " %{http_code}\n"
curl -s -X DELETE "$U/reservations/$ID" -d "{\"cancel_code\":\"$CODE\"}" -w " %{http_code}\n"
```

```text
{"date": "2028-04-03", "slots": [{"area": "north", "remaining": 40}, ...]}
{"id": "R…", "cancel_code": "…", "date": "2028-04-03", "area": "north"}
{"result": "forbidden"} 403
{"result": "ok"} 200
{"result": "already"} 409
```

`AWS_PROFILE`などで別のアカウントを使っているときは、`seed_slots.py`も同じアカウントで動かします。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 予約が500で、`reserved keyword: capacity` | 条件の中の`capacity`を`#cap`にしたか |
| どの日でも409 | 枠を入れたか。日付の形（`2028-04-03`）が合っているか |
| 429が返る | ステージの絞り（毎秒50件）を超えた |
| 503で`The Lambda function is being throttled` | 同時実行の上限。レッスン03で扱う |

!!! question "考えてみよう　`CA01-CAP-002-Q1`"

    「先に数を読んで、40未満なら予約を書く」を、トランザクションを使わずに2回の操作で作ると、何が起きますか。

!!! question "考えてみよう　`CA01-CAP-002-Q2`"

    取り消しの番号を、そのまま表に保存しない理由は何でしょうか。表を読める人が困ることを考えてください。

## Claudeと答え合わせしよう

```text
CA01-CAP-002-H1
app.py の reserve で、やり直しの回数と待ち時間をどう決めたか、一緒に見てください。
```

!!! essential "ここが大事"

    - 「数えてから書く」は、条件付きのトランザクションで1回にする
    - 断られた理由（満杯・受け付けていない・ぶつかった）で、返すものを変える
    - ぶつかったら少し待ってやり直し、続いたら503で送り直してもらう
    - 予約語（`capacity`）に気をつける。試して、ログで確かめる
    - 構成は全部コードにし、タグで印を付ける

## 片付け

レッスン03で、このAPIに負荷をかけます。続けて進めるなら、そのまま残します。今日はここまでにするなら、消します。

```bash
terraform destroy
```

!!! next "次のレッスン"

    次は、負荷試験と障害の試験です。100件を同時に送ってもちょうど40件になるか、設定を壊したら気づけるかを確かめます。
