---
id: CA01-CAP-003
title: 負荷と障害を試す：枠の取り合い、同時実行の上限、設定のずれ、データの戻し方
level: クラウド
area: 総合プロジェクト
required: true
time_min: 180
cost: 約1円（予約と空きの確認を合わせて約2,000回。PITRで戻した表を数分）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Lambda function scaling（concurrency）"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/lambda-concurrency.html"
  - title: "Throttle requests to your HTTP APIs"
    url: "https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-throttling.html"
  - title: "Amazon DynamoDB Transactions（transaction conflict handling）"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html"
  - title: "Restoring a DynamoDB table to a point in time"
    url: "https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/PointInTimeRecovery.Tutorial.html"
  - title: "Detecting and managing drift with Terraform"
    url: "https://developer.hashicorp.com/terraform/tutorials/state/resource-drift"
---

# 負荷と障害を試す：枠の取り合い、同時実行の上限、設定のずれ、データの戻し方

## このページでできるようになること

- 同じ枠へ一度にたくさん予約を送り、40件を超えないことを確かめられる
- いちばん多いとき（毎秒20件）を続け、95%が1秒以内かを測れる
- 試験で見つかった問題を、ログと数字から原因まで追える
- 設定を壊して、アラームで気づき、コードで戻す練習ができる
- PITRで、データを別の表に戻せる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/16-cap/02-build/` | レッスン02で作ったもの |
| `aws/16-cap/03-test/loadtest.py` | 自分で作る（`CA01-CAP-003-H1`） |
| `aws/16-cap/03-test/runbook.yml` | 自分で作る（`CA01-CAP-003-H2`） |

!!! mydiagram "今回作るアーキテクチャ"

    16章の最初のレッスンで描いた自分の構成図（`aws/16-cap/01-proposal/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図のどこに負荷と障害をかけるかを決めて試します
    - 試したことと結果を、図の該当する図形の横に書きこもう

## 案件の場面

!!! case "本番の前に、壊してみる"

    **森さん：** 4月の最初の月曜が本番です。それまでに、何を確かめますか。
    **真壁さん：** 2つです。1つは、混んでも40件を超えないか、遅くならないか。もう1つは、何か壊れたときに気づけるか、戻せるか。
    **真壁さん：** 本番で初めて困るより、いま困っておくほうがずっといい。

## まずイメージをつかもう

!!! analogy "例えると"

    負荷試験と障害の試験は、**避難訓練**に似ています。

    - 大勢が一度に出口に向かったら、詰まらないか（rush）
    - ふだんより多い人が、長い時間通っても大丈夫か（peak）
    - 火災報知器が鳴るか、鳴ったらだれが何をするか（アラームと手順書）

    **例えが合わないところ：** 訓練は本物の火を使いませんが、この試験では本当に設定を壊します。壊すのは、教材用に作った自分のリソースだけです。

```mermaid
flowchart LR
  LT["loadtest.py"] -->|"rush：100件を同時に"| API["予約API"]
  LT -->|"peak：毎秒20件を30秒"| API
  API --> R["結果<br>件数・p95・誤り"]
  R --> FIX["直す<br>やり直し・先に読む"]
  BR["設定を壊す"] --> AL["アラーム"] --> PL["terraform plan<br>ずれを見つける"] --> AP["apply で戻す"]
```

## 仕組みを知ろう

### 1. 2つの負荷試験

| 試験 | すること | 確かめること |
|---|---|---|
| rush | 同じ日・地区に100件の予約を、何本かで同時に送る | 201がちょうど40件、409が60件。5xxが0件 |
| peak | 空きの確認を、毎秒20件で30秒（600件） | 95%が1秒以内。5xx・429が0件 |

95%の値（p95）は、近い順位の方法で出します。100件なら、速い順に並べて95番目です。

### 2. 最初の試験で起きたこと

最初は、同時に20本で送りました。結果は、思ったものと違いました。

```text
rush：201 が21件、500 が1件、503 が78件
空きの確認：200 が124件、429 が9件、503 が167件
```

ログとメトリクスを見ると、原因は3つありました。

| 状態 | 原因 | どう分かったか |
|---|---|---|
| 503 | Lambdaの同時実行の上限（10）で断られた | 本文が`The Lambda function is being throttled`。Throttlesが245、ConcurrentExecutionsの最大が10 |
| 429 | ステージの絞り（瞬間100件）を超えた | API Gatewayが返す。関数は呼ばれていない |
| 500 | 同じ枠への同時の書き込み | ログに`TransactionCanceledException [TransactionConflict, None]` |

### 3. どう直したか

| 原因 | 直し方 |
|---|---|
| TransactionConflict | 少し待ってやり直す（最大8回）。書く前に枠を読み、いっぱいなら書かない。続いたら503 |
| 同時実行の上限 | 試験は上限の中（同時に8本）で行う。本番の前に、上限の引き上げを申請する |
| ステージの絞り | いたずら対策として残す。山（毎秒20件）は、絞り（毎秒50件）の中 |

直したあとは、次のとおりになりました。

```text
rush：201 が40件、409 が60件（5xx は0件）
peak：200 が600件、p95 141ms
```

もう一度試すと、peakで503が1件出ました。上限10の中でも、瞬間的に足りないことがあります。上限の引き上げは、稼働の前にすることとして手順書に書きます。

### 4. 障害の試験：設定のずれ

本番では、だれかがコンソールで設定を変えてしまうことがあります。わざと、関数の環境変数`TABLE`を、ない表の名前に変えました。

| できごと | 時間 |
|---|---|
| 5xxのアラームがALARMになる | 壊してから95秒 |
| `terraform plan`が、`TABLE`の違いを見つける（終了コード2） | すぐ |
| `terraform apply`で戻す | 11秒 |
| アラームがOKに戻る | 274秒 |

`terraform plan -detailed-exitcode`は、違いがあると終了コード2を返します。毎日動かせば、手での変更に気づけます。

### 5. データを戻す：PITR

PITRを有効にした表は、35日までの好きな時点に戻せます。戻すと、**新しい表**ができます。元の表は変わりません。

```bash
aws dynamodb restore-table-to-point-in-time --source-table-name uitho-aoba \
  --target-table-name uitho-aoba-restore --use-latest-restorable-time
```

新しい表ができるまで、4.1分かかりました。項目は、元の表と同じ167件でした。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆負荷試験 | 本番に近い量や、それより多い量を送って、速さと誤りを測る試験 |
| ☆p95 | 速い順に並べて95%の位置の値。たまに遅いものも見える |
| ☆スロットリング | 決めた量を超えた呼び出しを断ること（429・503） |
| ☆ドリフト | コードと、実際の設定がずれること |
| ☆手順書（ランブック） | アラームが鳴ったときに、見ること・することをまとめたもの |

## 負荷試験のプログラム　`CA01-CAP-003-H1`

**作るファイル：** `aws/16-cap/03-test/loadtest.py`

<!-- design:aws/16-cap/03-test/loadtest.py -->
**`loadtest.py`の設計**

1. `percentile(values, p)`：近い順位の方法。空なら0。
2. `call(method, url, body)`：1回呼んで`(状態コード, ミリ秒)`。つながらなければ状態コードは0。409なども例外にしない。
3. `summarize(results)`：`count`・`by_status`（キーは文字列）・`p50_ms`・`p95_ms`・`error_rate`（5xxと0を誤りに数える）。
4. `check(rush, peak, capacity, slo_ms)`：問題のリスト。`OVERSOLD`・`UNDERSOLD`・`ERRORS`・`THROTTLED`（429）・`SLOW`（peakのp95）。
5. `rush_test(base, date, area, n, workers)`：同じ枠へ`n`件を、`workers`本で同時に送る。
6. `peak_test(base, date, rps, seconds)`：空きの確認を、毎秒`rps`件の間隔で送る。
7. `main`：結果をJSONで出す。問題があれば終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-CAP-003-H1
```

チェックは、手元に小さな偽物のAPIを立てて確かめます。

## 手順書　`CA01-CAP-003-H2`

**作るファイル：** `aws/16-cap/03-test/runbook.yml`

<!-- design:aws/16-cap/03-test/runbook.yml -->
**`runbook.yml`の設計**

1. `system`・`contacts`（1番目と2番目に知らせる人）。
2. `alarms`：アラーム4つ。それぞれ`name`・`means`・`first_check`・`actions`・`escalate_after_min`。
3. `load_test`：`first_try`（最初の試験で分かったこと）・`fixes`・`rush`（`accepted`・`errors`）・`peak`（`rps`・`p95_ms`）。
4. `failure_tests`：設定を壊した試験（`detected_after_s`・`recovered_after_s`）と、PITRの試験（`restore_minutes`）。
5. `procedures`：毎週の枠・`restore`・変更のしかた・`cost_check`。
6. `pre_launch`：稼働の前にすること。同時実行の上限の引き上げと、アラームのメールの登録を入れる。
<!-- /design -->

```bash
python check.py CA01-CAP-003-H2
```

## 使って確かめよう：試験を動かす

レッスン02のAPIに、負荷をかけます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/16-cap/03-test
U=$(terraform -chdir=../02-build/infra output -raw api_url)
python loadtest.py --url $U --date 2028-04-05 --area west --n 100 --workers 8 --rps 20 --seconds 30
```

```text
{
 "rush": {"count": 100, "by_status": {"201": 40, "409": 60}, "p50_ms": …, "p95_ms": …, "error_rate": 0.0},
 "peak": {"count": 600, "by_status": {"200": 600}, "p50_ms": …, "p95_ms": 141.0, "error_rate": 0.0},
 "problems": []
}
```

続けて、設定を壊して戻します。

```bash title="一般形"
seq 始め 終わり              # 始めから終わりまでの数を、1行に1つ出す
for 変数 in $(seq 1 60); do コマンド; done   # 60回くり返す
```

```bash
FN=$(terraform -chdir=../02-build/infra output -raw function)
aws lambda update-function-configuration --function-name $FN \
  --environment 'Variables={TABLE=uitho-aoba-missing}' > /dev/null
for i in $(seq 1 60); do curl -s -o /dev/null "$U/slots?date=2028-04-03"; sleep 5; done   # 5分ほど呼び続ける
aws cloudwatch describe-alarms --alarm-names uitho-aoba-api-5xx --query 'MetricAlarms[0].StateValue'
terraform -chdir=../02-build/infra plan -detailed-exitcode; echo "exit=$?"
terraform -chdir=../02-build/infra apply
```

```text
"ALARM"
      ~ "TABLE" = "uitho-aoba-missing" -> "uitho-aoba"
exit=2
Apply complete! Resources: 0 added, 1 changed, 0 destroyed.
```

最後に、PITRで戻した表の件数を、元の表と比べます。

```bash
aws dynamodb restore-table-to-point-in-time --source-table-name uitho-aoba \
  --target-table-name uitho-aoba-restore --use-latest-restorable-time > /dev/null
aws dynamodb wait table-exists --table-name uitho-aoba-restore
for t in uitho-aoba uitho-aoba-restore; do aws dynamodb scan --table-name $t --select COUNT --query Count; done
aws dynamodb delete-table --table-name uitho-aoba-restore > /dev/null
```

戻した表はTerraformの外で作ったので、確かめたらすぐに消します。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| rushで503がたくさん | 同時実行の上限（Service Quotasの`Concurrent executions`）と、送る本数 |
| rushで500 | ログに`TransactionConflict`があるか。やり直しを入れたか |
| 201が40件より少ない | やり直しが尽きて503になっていないか（`UNDERSOLD`） |
| アラームが鳴らない | 5分に5回以上の5xxが出たか。呼び続けたか |
| 戻した表ができない | 同じ名前の表がすでにないか |

!!! question "考えてみよう　`CA01-CAP-003-Q1`"

    負荷試験を、本番と同じアカウント・同じ表で、本番の稼働後に行ってもよいでしょうか。

!!! question "考えてみよう　`CA01-CAP-003-Q2`"

    `terraform plan`で違いが見つかりました。すぐに`apply`で戻すのがよいときと、戻す前に確かめるべきときを考えてください。

## Claudeと答え合わせしよう

```text
CA01-CAP-003-H2
runbook.yml の pre_launch を見て、抜けているものがないか一緒に確かめてください。
```

!!! essential "ここが大事"

    - rushで「ちょうど40件」、peakで「p95が1秒以内」を、数で確かめる
    - 思った結果と違ったら、ログとメトリクスで原因まで追う
    - アカウントの上限（同時実行）は、試験で初めて分かることがある。稼働の前に引き上げる
    - 壊して、気づいて、戻すまでの時間を測る
    - 戻すときは新しい表ができる。確かめたら消す

## 片付け

レッスン04で、全部を消して残っていないことを確かめます。続けて進めるなら、そのまま残します。

!!! next "次のレッスン"

    次は、納品です。要件ごとに証拠をそろえ、引き継ぎの資料を作り、全部を消して何も残っていないことをプログラムで確かめます。
