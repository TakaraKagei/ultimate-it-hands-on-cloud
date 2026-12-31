---
id: CA01-EVNT-003
title: 複数の手順をつなぐ：Step Functionsで、やり直しと補償を設計する
level: クラウド
area: イベント駆動の処理
required: true
time_min: 240
cost: ほぼ0円（試験の数十回の実行なら、1円未満）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Handling errors in Step Functions workflows（Retry・Catch）"
    url: "https://docs.aws.amazon.com/step-functions/latest/dg/concepts-error-handling.html"
  - title: "StartExecution（Step Functions API Reference）"
    url: "https://docs.aws.amazon.com/step-functions/latest/apireference/API_StartExecution.html"
  - title: "AWS Step Functions pricing"
    url: "https://aws.amazon.com/step-functions/pricing/"
---

# 複数の手順をつなぐ：Step Functionsで、やり直しと補償を設計する

## このページでできるようになること

- いくつもの外のサービスを呼ぶ手順を、やり直しと「補償」（途中までやったことの取り消し）を含めて設計できる
- Step Functionsのステートマシンに、`Retry`と`Catch`で失敗の行き先を書ける
- 二度押しや再実行で、二重に請求しない仕組み（冪等キー）を作れる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/05-evnt/03-workflow/services/` | 最初からある（外のサービスのまねっこ。書き換えない） |
| `aws/05-evnt/03-workflow/statemachine.asl.json` | 自分で作る（`CA01-EVNT-003-H1`） |
| `aws/05-evnt/03-workflow/infra/main.tf` | 自分で作る（`CA01-EVNT-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。Step Functionsの標準ワークフローは、状態の移り変わり1回0.000025ドル（東京） |
| かかる時間 | `apply`は1分ほど |
| 作るもの | Lambda（まねっこ）、DynamoDB（呼ばれた記録）、ステートマシン |

!!! mydiagram "今回作るアーキテクチャ"

    05章の最初のレッスンで描いた自分の構成図（`aws/05-evnt/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の Lambda の後ろに、いくつもの手順をつなぐ仕組み（Step Functions）を描き足します
    - どの手順が失敗したら、どの手順を取り消すか（補償）を、図に書きこもう

## 案件の場面

!!! case "フォトブックの注文"

    **お客さま 森下さん：** 次は、アルバムを印刷した「フォトブック」を売りたいです。決済の会社と印刷会社、2つの外のサービスを使います。
    **先輩 真壁さん：** お金が動く手順は、「途中で失敗したらどうするか」が要です。カードの枠だけ押さえて、本が届かない、が一番困ります。手順を図にして、失敗の行き先を全部決めましょう。

注文の手順は、次の5つです。

1. 決済の与信（カードの枠を押さえる。まだ請求しない）
2. 本のPDFを作る
3. 印刷会社に入稿する
4. 売上を確定する（請求する）
5. 注文した人に知らせる

## まずイメージをつかもう

!!! analogy "例えると"

    ワークフローは、**旅行の手配の係**です。

    - 飛行機を押さえる → ホテルを押さえる → レンタカーを押さえる、と順に電話する
    - 電話がつながらなければ、少し待ってかけ直す（やり直し）
    - ホテルが満室で断られたら、押さえた飛行機をキャンセルしてから、お客さまに伝える（補償）
    - 同じお客さまの依頼が2回来ても、予約番号で同じ手配だと分かる（冪等キー）

    **例えが合わないところ：** 本物の係は、その場で臨機応変に考えます。ワークフローは、決めておいた失敗の行き先にしか進めません。だから、行き先を全部決めておきます。

```mermaid
flowchart TD
  A["決済の与信"] -->|"成功"| B["本の PDF"]
  A -->|"断られた（402）"| X["失敗：PaymentDeclined"]
  B --> C["入稿"]
  C -->|"成功"| D["売上の確定"]
  C -.->|"一時的な失敗<br>2・4・8秒…でやり直す"| C
  C -->|"断られた・やり直しても失敗"| E["与信の取り消し（補償）"]
  B -->|"失敗"| E
  E --> Y["失敗：PrintFailed"]
  D --> F["知らせる"]
```

## 仕組みを知ろう

### 1. 3種類の失敗

| 失敗 | 例 | どうするか |
|---|---|---|
| 一時的 | 印刷会社が混んでいる（503） | 間隔を広げながらやり直す |
| 断られた（まだ何も押さえていない） | カードが使えない（402） | そのまま失敗で終える |
| 断られた（途中まで進んでいる） | 入稿を断られた（422）、やり直しても失敗 | 押さえたもの（与信）を取り消してから、失敗で終える |

3つ目の「取り消し」を、補償（compensation）と呼びます。データベースの取引のように、全部を一度に巻き戻すことはできません。外のサービスには、取り消しの操作を呼んで、1つずつ戻します。

### 2. 二重に請求しない

ワークフローは、一時的な失敗でやり直します。もし、決済の会社では処理が終わっていたのに、返事だけが届かなかったら？　やり直すと、2回請求するおそれがあります。そこで、呼ぶたびに**冪等キー**を渡します。相手は、同じキーの2回目には、1回目の結果を返します。

冪等キーは、実行の名前（`$$.Execution.Name`）と操作の名前から作ります。注文のIDを実行の名前にすると、同じ名前の実行は、90日の間は1つしか作れません。二度押しで同じ注文の実行を始めても、新しい実行は作られません。

### 3. Step Functionsの書き方

各手順（`Task`）に、`Retry`と`Catch`を書きます。

| 項目 | 書くこと |
|---|---|
| `TimeoutSeconds` | 相手が返事をしないとき、待つ上限 |
| `Retry` | やり直すエラーの名前（`VendorTransient`など）、回数、間隔、倍率、`JitterStrategy: FULL` |
| `Catch` | やり直しても失敗したとき、断られたときの行き先 |

Lambdaの中で投げた例外のクラスの名前が、そのままエラーの名前になります。`VendorRejected`や`PaymentDeclined`は、やり直しても同じなので`Retry`に入れません。

### 4. Terraformで作るもの

| リソース | 気をつけること |
|---|---|
| まねっこのLambdaと、呼ばれた記録のDynamoDB | まねっこのロールは、その表の`GetItem`・`PutItem`だけ |
| ステートマシン（`aws_sfn_state_machine`） | `type = "STANDARD"`。定義は`templatefile`でJSONを読み、関数のARNを埋める |
| ステートマシンのロール | `lambda:InvokeFunction`を、その関数にだけ許す |

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ワークフロー | いくつもの手順の順番と、失敗したときの行き先を決めたもの |
| <span class="term-star">★</span>補償（compensation） | 途中まで進んだ手順を、取り消しの操作で1つずつ戻すこと |
| ☆冪等キー | 同じ依頼の2回目だと相手に分かるように渡す、決まった文字列 |
| ☆Saga（サーガ） | 補償を組み合わせて、複数のサービスにまたがる手順の整合をとるやり方 |

!!! question "考えてみよう　`CA01-EVNT-003-Q1`"

    いまの設計では、入稿の後に売上を確定します。

    - 売上の確定を、与信の直後（入稿の前）に行うと、何が困りますか。
    - 逆に、売上の確定が何度やり直しても失敗したら、どうしますか。本はもう印刷会社に入稿されています。

## 自分で書いてみよう　`CA01-EVNT-003-H1`

**作るファイル：** `aws/05-evnt/03-workflow/statemachine.asl.json`

<!-- design:aws/05-evnt/03-workflow/statemachine.asl.json -->
**`statemachine.asl.json`の設計**

1. `StartAt`は`ReservePayment`。成功の道は、`ReservePayment` → `RenderBook` → `SubmitPrint` → `CapturePayment` → `Notify`。
2. 各`Task`：
    - `Resource`は`arn:aws:states:::lambda:invoke`。`FunctionName`は`${services_arn}`（Terraformの`templatefile`で埋める）
    - `Payload`：`action`、`order.$: $.order`、`idempotency_key.$`（`States.Format('{}#<action>', $$.Execution.Name)`）
    - `ResultSelector`と`ResultPath`（`$.results.<action>`）で、結果を入力に足す
    - `TimeoutSeconds`と、`Retry`（Lambdaのサービスのエラー、`VendorTransient`と`States.Timeout`）
3. `ReservePayment`の`Catch`：`PaymentDeclined`は`Declined`（`Fail`）へ。
4. `RenderBook`・`SubmitPrint`の`Catch`：`States.ALL`は`CancelPayment`へ。`CancelPayment`は`Retry`を多めにして、`PrintFailed`（`Fail`）へ。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-EVNT-003-H1
```

## 自分で書いてみよう　`CA01-EVNT-003-H2`

**作るファイル：** `aws/05-evnt/03-workflow/infra/main.tf`

<!-- design:aws/05-evnt/03-workflow/infra/main.tf -->
**`infra/main.tf`の設計**

1. まねっこ：
    - `archive_file`で`../services/main.py`をzipにする
    - DynamoDBの表（キーは`key`、オンデマンド）と、ロググループ（7日）
    - Lambda（`python3.13`・`arm64`・`main.handler`）。表の名前は環境変数`CALLS_TABLE`
    - ロールの権限は、その表の`GetItem`・`PutItem`と、そのロググループへの書き込みだけ
2. ステートマシン：
    - `aws_sfn_state_machine`（`type = "STANDARD"`）
    - `definition = templatefile("../statemachine.asl.json", { services_arn = ... })`
    - ロールの権限は、その関数への`lambda:InvokeFunction`だけ
3. `output "state_machine_arn"`。
<!-- /design -->

```bash title="一般形"
aws stepfunctions start-execution --state-machine-arn ステートマシンのARN --input '入力のJSON'   # ワークフローを1回動かす
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-EVNT-003-H2
cd aws/05-evnt/03-workflow/infra
terraform init -backend-config="bucket=uitho-tfstate-xxxxxx"
terraform apply
aws stepfunctions start-execution --state-machine-arn $(terraform output -raw state_machine_arn) \
  --name o0001 --input '{"order":{"order_id":"o0001","scenario":{"print":"transient:2"}}}'
```

### 確かめる

実際に動かした結果です。5つの注文で流しました。

| 注文のシナリオ | 結果 | 通った手順 |
|---|---|---|
| ふつう | 成功・11.9秒 | 与信 → PDF → 入稿 → 確定 → 通知 |
| 印刷会社が2回だけ混む | 成功・20.2秒（入稿の失敗2回） | やり直して、最後まで |
| 印刷会社がずっと混む | 失敗・17.4秒（入稿の失敗5回） | 入稿をあきらめ、**与信を取り消して**PrintFailed |
| 入稿を断られる | 失敗・11.8秒（失敗1回） | やり直さずに、**与信を取り消して**PrintFailed |
| カードが使えない | 失敗・9.6秒 | 何もせずにPaymentDeclined |

`JitterStrategy: FULL`にしているので、やり直しの間隔は、0から上限までのランダムになります。大勢が同時に失敗しても、やり直しが同じ瞬間に集まりません。

**二度押し**

| 試したこと | 結果 |
|---|---|
| 同じ名前・同じ入力の実行をもう一度始める | 同じ実行が返り、新しい実行は作られない |
| 同じ名前・違う入力 | `ExecutionAlreadyExists` |

実行の名前で二度押しを止め、冪等キーで、やり直しによる二重の請求を止めます。2つの仕組みで守っています。

!!! question "考えてみよう　`CA01-EVNT-003-Q2`"

    この注文は、Step Functionsの「標準」で作りました。Step Functionsには、もっと安くて速い「Express」もあります。

    - Expressを選ぶと、この注文の手順で何が困りますか（1回だけ動くか、どれだけ続けられるか、履歴）。
    - Expressが向いているのは、どんな処理ですか。05章の写真の処理は、どうですか。

## Claudeと答え合わせしよう

```text
CA01-EVNT-003-H1
statemachine.asl.json を見て、お金だけ押さえたまま終わる道や、二重に請求する道が残っていないか、一緒にたどってください。
```

!!! essential "ここが大事"

    - 失敗を3つに分ける：やり直す、そのまま終える、補償してから終える
    - 補償は、外のサービスの「取り消し」を呼んで1つずつ戻す。取り消しは確実に成功させる
    - やり直しがある限り、冪等キーで二重の請求を防ぐ。キーは、再実行しても変わらないものから作る

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Retry`が効かない | エラーの名前が、Lambdaの例外のクラスの名前と同じか |
| 断られたのに何度もやり直す | `Retry`に`States.ALL`や、ずっと失敗するエラーを入れていないか |
| `apply`で`AccessDenied`（ステートマシンの作成） | ステートマシンのロールに、関数を呼ぶ権限が付く前に作ろうとしていないか |

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/05-evnt/03-workflow
(cd infra && terraform destroy)
```

!!! next "次の章"

    06章では、さくら書店チェーンの売上データを集めて分析する、データ分析基盤を作ります。
