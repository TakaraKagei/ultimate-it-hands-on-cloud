---
id: CA01-SVLS-002
title: AWSで作る：API Gateway・Lambda・DynamoDB・Cognito
level: クラウド
area: サーバーレスのAPI
required: true
time_min: 240
cost: ほぼ0円（使った分だけ。試験の会員は無料枠の1万人の中）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "TransactWriteItems（Amazon DynamoDB API Reference）"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_TransactWriteItems.html"
  - title: "Reserved words in DynamoDB"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/ReservedWords.html"
  - title: "Controlling access to HTTP APIs with JWT authorizers"
    url: "https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-jwt-authorizer.html"
  - title: "Throttle requests to your HTTP APIs"
    url: "https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html"
  - title: "Lambda quotas（Concurrent executions）"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/gettingstarted-limits.html"
  - title: "Configuring reserved concurrency（Lambda）"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/configuration-concurrency.html"
  - title: "Moto: Mock AWS Services"
    url: "https://docs.getmoto.org/"
---

# AWSで作る：API Gateway・Lambda・DynamoDB・Cognito

## このページでできるようになること

- 申し込みの処理を、条件付きの取引で書き、まねっこ（moto）のテストで確かめられる
- JWTのオーソライザーで、ログインした人だけがAPIを呼べるようにできる
- Lambdaの権限を、そのテーブルの要る操作だけに絞れる
- 本物で、同時に申し込んでも定員を超えないことを確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/04-svls/02-api/src/entry.py` | 自分で作る（`CA01-SVLS-002-H1`） |
| `aws/04-svls/02-api/infra/` | 自分で作る（`CA01-SVLS-002-H2`）：9個の`.tf` |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。API Gateway・Lambda・DynamoDBは使った分だけ。Cognitoは、月1万人までのログインが無料 |
| かかる時間 | `apply`は約25秒。`destroy`は約20秒 |
| 作るもの | 19個のリソース（テーブル、定員の項目2つ、ユーザープール、Lambda、API など） |
| 気をつけること | 試験の会員は`@example.com`で作り、`MessageAction=SUPPRESS`でメールを送らない |

!!! mydiagram "今回作るアーキテクチャ"

    04章の最初のレッスンで描いた自分の構成図（`aws/04-svls/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（Cognito・API Gateway・Lambda・DynamoDB）です
    - 図の「取引で書く」矢印で、どの2つの項目を書くかを書きこもう

## 案件の場面

!!! case "コードを書くところから"

    **先輩 真壁さん：** 今回は、申し込みの処理を自分で書いてもらう。まず手元のテストで「定員を超えない」「二重にならない」を確かめてから、クラウドに載せよう。
    **あなた：** 本物のDynamoDBを使わずに、moto（AWSのまねっこ）でテストします。

## まずイメージをつかもう

!!! analogy "例えると"

    API GatewayのJWTオーソライザーは、**会場の入口の受付**です。

    - リストバンド（トークン）を見て、本物で期限内なら通す
    - 中のスタッフ（Lambda）は、リストバンドに書かれた番号（`sub`）だけを信じる。本人が「私は○○です」と言っても信じない

    **例えが合わないところ：** 本物の受付は人が目で見ますが、オーソライザーは署名を計算で確かめます。偽物を見逃すことはありません。

```mermaid
flowchart LR
  U["申し込む人"] -->|"ログイン"| C["Cognito<br>（Lite）"]
  C -->|"ID トークン"| U
  U -->|"Authorization: Bearer ..."| G["API Gateway<br>JWT オーソライザー<br>流量の上限"]
  G -->|"sub を渡す"| L["Lambda（arm64）<br>entry.py"]
  L -->|"条件付きの取引"| D[("DynamoDB<br>ENTRY#… / RACE#…")]
  V["だれでも"] -->|"GET /slots"| G
```

## 仕組みを知ろう

### 1. 申し込みの取引と、失敗の理由

`TransactWriteItems`が条件で取り消されると、`TransactionCanceledException`になり、`CancellationReasons`に項目ごとの理由が入ります。

| 理由 | 意味 | 返すもの |
|---|---|---|
| 1つ目（申し込み）が`ConditionalCheckFailed` | もう申し込んでいる | 同じ種目なら200（すでにある申し込み）、別の種目なら409 |
| 2つ目（数え上げ）が`ConditionalCheckFailed` | 定員に達した | 409 |
| `TransactionConflict` | ほかの取引と、同じ項目でぶつかった | 少し待ってやり直す |

`ReturnValuesOnConditionCheckFailure: ALL_OLD`を付けると、すでにある申し込みが理由と一緒に返ってきます。読み直しが要りません。

### 2. 予約語

`capacity`はDynamoDBの予約語です。条件に`entered < capacity`とそのまま書くと、`ValidationException`になります。`#cap`のような名前に置き換え、`ExpressionAttributeNames`で`capacity`を指します。

### 3. Terraformと、アプリが変える値

定員の項目は`aws_dynamodb_table_item`で作ります。ただし、`entered`はアプリが増やすので、Terraformがそのまま管理すると、次の`apply`で0に戻ってしまいます。`lifecycle { ignore_changes = [item] }`で、作った後は触らないようにします。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>JWTオーソライザー | API Gatewayの機能。トークンの署名・発行元・宛先・期限を確かめ、通ったものだけをLambdaに渡す |
| <span class="term-star">★</span>同時実行数（Lambda） | 同じ瞬間に動いているLambdaの数。アカウントごとに上限がある |
| ☆moto | AWSのサービスのまねをするPythonのライブラリ。本物を使わずにテストできる |
| ☆予約語 | DynamoDBの式の中で、そのままでは属性の名前に使えない言葉 |

!!! question "考えてみよう　`CA01-SVLS-002-Q1`"

    取り消し（`DELETE /entries/me`）では、まず申し込みを読み、その種目で取引を作っています。

    - 「読む」と「取引」の間に、同じ人が別の端末で取り消しを押したら、どうなりますか。`entered`が2回減ることはありますか。
    - 模範解答の取引の条件（`category = :cat`と`entered > :zero`）は、それぞれ何を守っていますか。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`src/entry.py`に、マラソン大会の申し込みを受け付けるLambdaの関数を書きます。データはDynamoDBに置き、PythonのライブラリのBoto3で読み書きします。

- `handler`：APIのルートで、`apply`・`cancel`・`slots`に分ける
- `apply`：申し込みを書き、同時に種目の申し込み数を1つ増やす。定員を超えるなら書かない
- `cancel`：申し込みを消し、申し込み数を1つ減らす
- `slots`：2つの種目の残り枠を返す

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | クライアントを作る | ファイルの最初で、DynamoDBのクライアントを1つだけ作る |
| 2 | 項目を書く・読む | `apply`で申し込みを書き、`cancel`で申し込みを読む |
| 3 | 条件を付けて書く・失敗を受け止める | `apply`で、同じ人が2回申し込めないようにし、だめなら409を返す |
| 4 | 2つの書き込みを、1つの取引にする | `apply`と`cancel`で、申し込みと申し込み数を一緒に変える |
| 5 | いくつかの項目を、まとめて読む | `slots`で、2つの種目の項目を読む |
| 6 | 日時を、数（UNIX時間）にする | `apply`で、申し込みの項目に有効期限`expires_at`を入れる |

この講座で初めて、PythonからAWSを操作します。AWSのPythonのライブラリは**boto3**です。書く前に、DynamoDBの操作を、手元で小さく試します。

本物のDynamoDBは使いません。**moto**（AWSのまねをするライブラリ。用語の表を参照）を使うと、boto3の呼び出しが、手元の作り物のDynamoDBに届きます。クラウドに何も作らず、費用もかかりません。どちらも、00章で入れた仮想環境に入っています。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. クライアントを作る

**目的：** `entry.py`は、DynamoDBを操作するクライアントを作ってから使います。ここではAWSに何も作らずに試せるように、AWSのまねをするライブラリ（moto）の中で作ります。

`mock_aws()`の`start()`から`stop()`までの間は、boto3の呼び出しが、まね（moto）に届きます。`boto3.client("サービス名")`で、そのサービスを操作する**クライアント**を作ります。練習用に、表を1つ作ります（本番では、表はTerraformで作ります）。

```python title="一般形"
ddb = boto3.client("dynamodb")
ddb.create_table(TableName="表名", KeySchema=キーの決まり, AttributeDefinitions=項目の型, BillingMode="PAY_PER_REQUEST")
```

```pycon
>>> from moto import mock_aws
>>> mock = mock_aws()
>>> mock.start()
>>> import boto3
>>> ddb = boto3.client("dynamodb", region_name="ap-northeast-1")
>>> keys = [{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}]
>>> attrs = [{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}]
>>> r = ddb.create_table(TableName="entry", KeySchema=keys, AttributeDefinitions=attrs, BillingMode="PAY_PER_REQUEST")
>>> r["TableDescription"]["TableStatus"]
'ACTIVE'
```

boto3の呼び出しは、キーワード引数でリクエストを渡し、返事を辞書で返します。

### 2. 項目を書く・読む

**目的：** `apply`は申し込みを1件の項目として書き、`cancel`は会員の申し込みを読みます。DynamoDBでの値の書き方と、書く・読む操作を試します。

`client("dynamodb")`では、値を`{"S": 文字列}`（文字列）や`{"N": "数"}`（数。**数も文字列で渡す**）の形で書きます。`put_item`で書き、`get_item`でキーを指定して読みます。読んだ項目は、返事の`"Item"`に入っています。

```python title="一般形"
ddb.put_item(TableName="表名", Item={"項目": {"S": "文字列"}, "項目": {"N": "数"}})   # 1件書く
ddb.get_item(TableName="表名", Key={"キーの項目": {"S": "値"}})["Item"]          # キーで1件読む
```

```pycon
>>> key = {"pk": {"S": "RACE#2027"}, "sk": {"S": "CAT#half"}}
>>> item = {**key, "capacity": {"N": "2"}, "entered": {"N": "0"}}
>>> r = ddb.put_item(TableName="entry", Item=item)
>>> r["ResponseMetadata"]["HTTPStatusCode"]
200
>>> r = ddb.get_item(TableName="entry", Key=key)
>>> r["Item"]["entered"]
{'N': '0'}
>>> int(r["Item"]["entered"]["N"])
0
```

`{**key, …}`は、辞書`key`の中身を広げて、新しい辞書に入れる書き方です。項目がないとき、返事に`"Item"`はありません。`r.get("Item")`で`None`になるかを確かめます。

### 3. 条件を付けて書く・失敗を受け止める

**目的：** 同じ会員が2回申し込むと、申し込みが2つになってしまいます。`apply`は「まだこの会員の申し込みがないとき」だけ書き、書けなかったら、その失敗を受け止めて409を返します。

`ConditionExpression`に条件を書くと、条件が成り立つときだけ書きます。`attribute_not_exists(pk)`は「まだこのキーの項目がない」という条件です。成り立たないと、boto3は`ClientError`というエラーを起こします。どんな失敗かは、`e.response["Error"]["Code"]`で分かります。

```pycon
>>> from botocore.exceptions import ClientError
>>> try:
...     ddb.put_item(TableName="entry", Item=item, ConditionExpression="attribute_not_exists(pk)")
... except ClientError as e:
...     print(e.response["Error"]["Code"])
...
ConditionalCheckFailedException
```

### 4. 2つの書き込みを、1つの取引にする

**目的：** 申し込みを書いたのに申し込み数を増やせないと、数が合わなくなります。`apply`と`cancel`は、2つの書き込みを「両方とも成功するか、両方とも取り消すか」の1つの取引にします。

`transact_write_items`は、いくつかの書き込みを1つの**取引**にします。どれか1つの条件でも外れたら、全部を取り消します。`TransactItems`に、`{"Put": {…}}`（書く）や`{"Update": {…}}`（変える）を並べます。

`Update`の`UpdateExpression`は、どう変えるかの式です。式の中の`:one`は値の置き場所で、`ExpressionAttributeValues`に中身を書きます。`#cap`は名前の置き場所で、`ExpressionAttributeNames`に本当の名前（予約語の`capacity`）を書きます。

```python title="一般形"
ddb.transact_write_items(TransactItems=[{"Put": 書く内容}, {"Update": 変える内容}])   # 全部成功か、全部取り消しか
```

```pycon
>>> def enter(member):
...     put = {"TableName": "entry", "Item": {"pk": {"S": "ENTRY#" + member}, "sk": {"S": "RACE#2027"}}, "ConditionExpression": "attribute_not_exists(pk)"}
...     update = {"TableName": "entry", "Key": key, "UpdateExpression": "SET entered = entered + :one", "ConditionExpression": "entered < #cap", "ExpressionAttributeNames": {"#cap": "capacity"}, "ExpressionAttributeValues": {":one": {"N": "1"}}}
...     ddb.transact_write_items(TransactItems=[{"Put": put}, {"Update": update}])
...
>>> enter("u1")
>>> enter("u2")
>>> try:
...     enter("u3")
... except ClientError as e:
...     print(e.response["Error"]["Code"])
...     print([x["Code"] for x in e.response["CancellationReasons"]])
...
TransactionCanceledException
['None', 'ConditionalCheckFailed']
```

定員2人なので、3人目は取り消されました。`CancellationReasons`には、並べた順に理由が入ります。1つ目（申し込み）は`None`（問題なし）、2つ目（数え上げ）が`ConditionalCheckFailed`（条件が外れた）なので、「定員に達した」と分かります。

### 5. いくつかの項目を、まとめて読む

**目的：** `slots`は、フルマラソンと10kmの2つの種目の残り枠を返します。2回に分けて読まずに、まとめて読みます。

`batch_get_item`は、キーをいくつも渡して、まとめて読みます。返事の`"Responses"`の、表の名前のところに、項目のリストが入っています。

```python title="一般形"
ddb.batch_get_item(RequestItems={"表名": {"Keys": [キー, キー]}})["Responses"]["表名"]   # まとめて読む
```

```pycon
>>> r = ddb.batch_get_item(RequestItems={"entry": {"Keys": [key]}})
>>> r["Responses"]["entry"][0]["entered"]
{'N': '2'}
>>> mock.stop()
```

### 6. 日時を、数（UNIX時間）にする

**目的：** 大会が終わった申し込みは、DynamoDBが自動で消すようにします。そのための有効期限は、日時ではなく、1970年からの秒数で入れます。

DynamoDBの有効期限（TTL）には、1970年1月1日からの秒数（**UNIX時間**）を、数で入れます。`datetime`の`.timestamp()`で、その秒数になります。

```pycon
>>> import datetime
>>> d = datetime.datetime(2027, 6, 12, tzinfo=datetime.timezone.utc)
>>> d.timestamp()
1812758400.0
>>> str(int(d.timestamp()))
'1812758400'
```

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CA01-SVLS-002-H1`

**作るファイル：** `aws/04-svls/02-api/src/entry.py`

<!-- design:aws/04-svls/02-api/src/entry.py -->
**`entry.py`の設計**

1. 環境変数：`TABLE`・`RACE_ID`・`RACE_DATE`。DynamoDBのクライアントは、実行環境ごとに1つだけ作る。
2. `handler(event, context)`：
    - `routeKey`で分ける：`POST /entries`・`GET /entries/me`・`DELETE /entries/me`・`GET /slots`
    - 会員は`requestContext.authorizer.jwt.claims.sub`から取る。なければ401（`GET /slots`は不要）
3. `apply`：
    - 入力を確かめる（種目、氏名1〜50文字、生年月日、大会の日に16歳以上、電話番号）。だめなら400
    - 申し込みの`Put`（`attribute_not_exists(pk)`）と数え上げの`Update`（`entered < #cap`）を1つの取引に
    - 上の表のとおりに、200・201・409を返す。`TransactionConflict`は、待ち時間を増やしながら数回やり直す
4. `cancel`：申し込みを読み、`Delete`（`category = :cat`）と`Update`（`entered > :zero`）の取引。
5. `slots`：2つの種目の項目を`BatchGetItem`で読み、残り枠を返す。
6. ログは1行のJSON（ルート、状態コード、かかった時間）。氏名・生年月日・連絡先は出さない。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SVLS-002-H1
```

このチェックは、motoでテーブルを作り、あなたの`handler`を呼びます。定員2の種目に5人が申し込む、同じ人が2回送る、取り消して空いた枠に別の人が申し込む、などを確かめます。

!!! tip "motoが見つけてくれた間違い"

    模範解答を作ったとき、はじめは`entered < capacity`と書いていました。motoのテストで`Attribute name is a reserved keyword; reserved keyword: capacity`が出て、本物に載せる前に気づけました。

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、APIの仕組み（DynamoDBのテーブル・Cognitoのログイン・Lambda・API Gateway）を作ります。

- `data.tf`：テーブルと、種目ごとの定員の項目を作る
- `auth.tf`：会員のログインのしくみ（ユーザープールとクライアント）を作る
- `api.tf`：APIのルートを作り、Lambdaにつなぐ

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | for_each：キーを決めて、同じものを作る | `data.tf`で、種目ごとの定員の項目を`var.capacity`から作る |
| 2 | toset：リストを、集合にする | `for_each`に、ルートの名前のリストを渡す |
| 3 | concat と tostring | `auth.tf`で、確かめるときだけ管理者のログインを足す。`data.tf`で、定員の数を文字にする |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/04-svls
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/04-svls
```

### 1. for_each：キーを決めて、同じものを作る

**目的：** 定員の項目は、`{ full = 2000, 10k = 3000 }`のように、種目ごとに1つずつ作ります。番号ではなく種目の名前で作ると、あとで種目を足したり消したりしても、ほかの項目が作り直されません。

02章の`count`は「番号」で同じものを作りました。`for_each`は、マップか集合の**キー**ごとに作ります。中では、`each.key`（キー）と`each.value`（値）を使えます。作ったものは`種類.名前["キー"]`で指します。

番号ではなくキーで区別するので、途中の1つを消しても、ほかのものの名前がずれません（`count`だと、番号がずれて作り直しになることがあります）。

```hcl title="一般形"
resource "種類" "名前" {
  for_each = マップか集合        # キーごとに作る
  引数     = each.key や each.value を使った式
}
# 指すとき：種類.名前["キー"]
```

`map(number)`は「値が数のマップ」という種類です。`main.tf`に次のように書きます。

```hcl title="aws/try/04-svls/main.tf"
variable "capacity" {
  type    = map(number)
  default = { half = 2000, "10k" = 1000 }
}

resource "terraform_data" "counter" {
  for_each = var.capacity
  input    = "CAT#${each.key} の定員は ${each.value}"
}
```

`10k`のように数字で始まるキーは、`"`で囲みます。`terraform init`のあと、`plan`で確かめます。

```text
$ terraform plan
Terraform will perform the following actions:

  # terraform_data.counter["10k"] will be created
  + resource "terraform_data" "counter" {
      + id     = (known after apply)
      + input  = "CAT#10k の定員は 1000"
      + output = (known after apply)
    }

  # terraform_data.counter["half"] will be created
  + resource "terraform_data" "counter" {
      + id     = (known after apply)
      + input  = "CAT#half の定員は 2000"
      + output = (known after apply)
    }

Plan: 2 to add, 0 to change, 0 to destroy.
```

### 2. toset：リストを、集合にする

**目的：** `for_each`には、マップか集合しか渡せません。ルートの名前のように、リストで持っているものを渡すときは、集合に直します。

`for_each`には、リストをそのまま渡せません。`toset(リスト)`で**集合**（同じものを2つ持たない、順番のないまとまり）にします。集合のときは、`each.key`と`each.value`は同じ値です。

```console
$ terraform console
> toset(["POST /entries", "GET /entries/me", "POST /entries"])
toset([
  "GET /entries/me",
  "POST /entries",
])
> exit
```

同じ`"POST /entries"`は、1つになりました。

### 3. concat と tostring

**目的：** `auth.tf`のクライアントは、ふだんはSRPのログインだけを許し、動作確認のときだけ管理者のログインを足します。また、DynamoDBの項目では数も文字で渡すので、`data.tf`は定員の数を文字にします。

`concat(リスト, リスト)`は、リストをつないで1つにします。条件式と組み合わせると、「条件が成り立つときだけ、要素を足す」ができます。`tostring(値)`は、値を文字列にします（DynamoDBの項目では、数も文字列で渡すためです）。

```console
$ terraform console
> concat(["ALLOW_USER_SRP_AUTH"], ["ALLOW_REFRESH_TOKEN_AUTH"])
[
  "ALLOW_USER_SRP_AUTH",
  "ALLOW_REFRESH_TOKEN_AUTH",
]
> concat(["ALLOW_USER_SRP_AUTH"], false ? ["ALLOW_ADMIN_USER_PASSWORD_AUTH"] : [])
[
  "ALLOW_USER_SRP_AUTH",
]
> tostring(2000)
"2000"
> exit
```

## 自分で書いてみよう　`CA01-SVLS-002-H2`

**作るファイル：** `aws/04-svls/02-api/infra/`の9個

<!-- design:aws/04-svls/02-api/infra -->
**`infra/`の設計**

1. `versions.tf`（`aws`と`archive`）・`backend.tf`（`key = "04-svls/aws.tfstate"`）・`providers.tf`・`variables.tf`。
2. `data.tf`：
    - テーブル（`PAY_PER_REQUEST`、`pk`・`sk`、TTLは`expires_at`、ポイントインタイムリカバリ）
    - 定員の項目（`for_each = var.capacity`、`ignore_changes = [item]`）
3. `auth.tf`：
    - ユーザープール（`user_pool_tier = "LITE"`、メールでログイン、パスワードの決まり）
    - クライアント（`generate_secret = false`、SRP）。動作確認のときだけ、変数で管理者のログインを許す
4. `lambda.tf`：
    - `archive_file`で`src/entry.py`をzipに、ロググループ（30日）
    - ロールと、テーブルへの要る操作だけの権限
    - `python3.13`・`arm64`・256MB・10秒
5. `api.tf`：
    - HTTP API（CORSは受付サイトのドメインだけ）、JWTのオーソライザー（発行元と宛先）
    - 3つのルートにJWT、`GET /slots`はなし
    - `$default`ステージ（流量の上限、アクセスログ）、`aws_lambda_permission`
6. `outputs.tf`：`api_url`・`user_pool_id`・`client_id`・`table`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SVLS-002-H2
```

### 作って確かめる

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/04-svls/02-api/infra
terraform init -backend-config="bucket=自分の状態ファイルのバケット"
terraform apply -var 'capacity={half=5,"10k"=3}' -var allow_admin_auth=true
```

試すときは、定員を小さくします。実際の結果です（19個を23秒で作成）。

| 試したこと | 結果 |
|---|---|
| `GET /slots`（ログインなし） | 200 `{"remaining": {"10k": 3, "half": 5}}` |
| トークンなし・でたらめなトークンで申し込む | どちらも401（Lambdaは呼ばれない） |
| 会員Aがハーフに申し込む | 201 |
| 会員Aがもう一度ハーフに申し込む | 200（`already: true`） |
| 会員Aが10kに申し込む | 409「すでに別の種目に申し込んでいます」 |
| 残り4枠に、30人が同時に申し込む | 201が4件、409（定員）が8件、**503が18件** |
| 会員Aが取り消す → もう一度取り消す | 200 → 404。残り枠は1つ戻った |

ハーフの`entered`は定員の5のまま、申し込みの項目も5件で、定員は超えませんでした。Cognitoのユーザープールは`LITE`になっていました。`entered`が変わった後も、`terraform plan`は「No changes」でした。

**503は何だったのか**

API Gatewayのアクセスログに、理由が残っていました。

```text
18 ('POST /entries', '503', 'The Lambda function is being throttled. Try again later.')
```

このアカウントのLambdaの同時実行数の上限は**10**でした。新しいアカウントでは、上限が低く決められていることがあります。

```bash
aws lambda get-account-settings --query 'AccountLimit.ConcurrentExecutions'
```

上限が10だと、関数ごとの同時実行数の予約（`reserved_concurrent_executions`）もできません。予約できるのは「予約されていない分 − 100」までだからです。本番の前に、Service Quotasで上限の引き上げを申し込みます。どう備えるかは、04で詳しく試します。

!!! question "考えてみよう　`CA01-SVLS-002-Q2`"

    はじめてのリクエスト（`GET /slots`）は、Lambdaの中だけで約1.07秒かかりました。2回目からは数十ミリ秒でした。ログには`Init Duration: 353.26 ms`も出ていました。

    - 最初の1回だけ遅いのは、なぜですか（2つの理由を挙げてください）。
    - 受付開始の10:00ちょうどに、これが大勢に起きないようにするには、どうすればよいですか。費用とあわせて考えてください。

## Claudeと答え合わせしよう

```text
CA01-SVLS-002-H1
entry.py を見て、同時に申し込まれたときに、定員を超えたり、entered がずれたりする道が残っていないか確かめてください。
```

!!! essential "ここが大事"

    - 「定員を超えない」は、手元のテスト（moto）で確かめてから、本物で確かめる
    - 会員はトークンの`sub`から。オーソライザーを通らないリクエストは、Lambdaまで来ない
    - アプリが変える値を、Terraformに戻させない（`ignore_changes`）
    - アカウントの上限（Lambdaの同時実行数など）を、早めに確かめる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Attribute name is a reserved keyword` | `capacity`などの予約語を、`#名前`と`ExpressionAttributeNames`で置き換える |
| トークンを付けても401 | IDトークンを使っているか（アクセストークンには`aud`がない）。`audience`がクライアントのIDか |
| 503「The Lambda function is being throttled」 | アカウントの同時実行数の上限。`get-account-settings`で確かめる |
| `apply`のたびに残り枠が戻る | 定員の項目に`ignore_changes = [item]`を付けたか |

## 片付け

```bash title="一般形"
aws dynamodb list-tables                            # 表の一覧
aws cognito-idp list-user-pools --max-results 数     # ユーザープールの一覧
```

```bash
terraform destroy -var 'capacity={half=5,"10k"=3}' -var allow_admin_auth=true
aws dynamodb list-tables
aws cognito-idp list-user-pools --max-results 20
```

ユーザープールを消すと、試験の会員も一緒に消えます。実際には19個が18秒で消えました。

!!! next "次のレベル"

    次のレッスンでは、受付開始の集中に耐えられるかを、Lambdaの同時実行数やAPI Gatewayの制限から見積もり、送り直しの決まりを作ります。
