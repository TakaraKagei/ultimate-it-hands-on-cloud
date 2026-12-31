---
id: CA01-OPS-002
title: CloudWatchで見張る：燃え方のアラーム・ダッシュボード・Logs Insights・X-Ray
level: クラウド
area: 監視と障害対応
required: true
time_min: 180
cost: 約10円（Lambda・API Gateway・CloudWatch を1時間ほど。ほとんど無料枠に収まる）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Using Amazon CloudWatch alarms（複合アラーム・メトリクスの計算）"
    url: "https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/AlarmThatSendsEmail.html"
  - title: "Monitor CloudWatch metrics for HTTP APIs in API Gateway"
    url: "https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-metrics.html"
  - title: "Analyzing log data with CloudWatch Logs Insights"
    url: "https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AnalyzingLogData.html"
  - title: "Visualize Lambda function invocations using AWS X-Ray"
    url: "https://docs.aws.amazon.com/lambda/latest/dg/services-xray.html"
  - title: "Amazon CloudWatch pricing"
    url: "https://aws.amazon.com/cloudwatch/pricing/"
---

# CloudWatchで見張る：燃え方のアラーム・ダッシュボード・Logs Insights・X-Ray

## このページでできるようになること

- 01のSLOを、CloudWatchのメトリクスの計算と複合アラームで、2つの窓の燃え方のアラームにできる
- わざと障害を起こし、アラームが鳴るまでと止まるまでの時間を測れる
- Logs Insightsで失敗の内訳を数え、X-Rayで遅い呼び出しを見つけられる
- 「遅さが失敗に変わる」ことと、入口で測る理由を、実際の数字で説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/11-ops/app/` | 最初からある（こだまECのAPI） |
| `aws/11-ops/02-cloudwatch/infra/` | 自分で作る（`CA01-OPS-002-H1`） |
| `aws/11-ops/02-cloudwatch/traffic.py`・`results.yml` | 自分で作る（`CA01-OPS-002-H2`） |
| `aws/11-ops/02-cloudwatch/switch.sh` | 自分で作る（演習のスイッチ。チェックはなし） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約10円。Lambda・API Gateway・ログは、この量ならほとんど無料枠に収まる。アラームは1つ月$0.10ほど、ダッシュボードは3つまで無料 |
| かかる時間 | 書くのに約1時間、実験に約1時間（通信を流しながら待つ） |
| 必要なもの | AWS CLI・Terraform。Pythonの標準ライブラリだけ（`traffic.py`） |
| 作るもの | Lambda`uitho-kodama-api`、HTTP API、ロググループ2つ、アラーム4つ、ダッシュボード`uitho-kodama`、SNSトピック。タグ`project=uitho-cloud` |

!!! mydiagram "今回作るアーキテクチャ"

    11章の最初のレッスンで描いた自分の構成図（`aws/11-ops/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（HTTP API・Lambda・ログ・アラーム・SNS・ダッシュボード）です
    - 図のアラームに、どの窓（1時間と5分・3日と6時間）で見るかを書きこもう

## 案件の場面

!!! case "本当に鳴るか、鳴りすぎないか"

    **先輩 真壁さん：** 01の設計を、CloudWatchで作ろう。作ったら、わざと決済を失敗させて、アラームが何分で鳴るかを測る。
    **エンジニア 遠野さん：** 直したあと、いつまでも鳴り続けるのは困ります。
    **真壁さん：** それも測ろう。遅くしたときにどうなるかも、試しておきたい。

## まずイメージをつかもう

!!! analogy "例えると"

    2つの窓のアラームは、**煙と熱の両方を見る火災報知器**です。

    - 短い窓（5分）は煙のセンサー。すぐ反応するが、料理の湯気でも鳴る
    - 長い窓（1時間）は熱のセンサー。本当の火事でないと上がらないが、火が消えても、しばらく熱が残る
    - 両方が反応したときだけ、ベルを鳴らす（複合アラーム）。湯気では鳴らず、火が消えれば煙が引いて止まる

    **例えが合わないところ：** 本物の報知器は場所ごとに付けますが、ここでは同じ「注文の失敗の割合」を、時間の長さを変えて2回見ています。

```mermaid
flowchart LR
  T["traffic.py<br>1秒に約5件"] --> G["API Gateway<br>（HTTP API）"]
  G --> L["Lambda<br>uitho-kodama-api"]
  G -- "Count・5xx・Latency<br>（Method・Resource ごと）" --> CW["CloudWatch<br>メトリクス"]
  G -- アクセスログ --> AL[("ロググループ<br>api-access")]
  L -- "JSON のログ" --> LL[("ロググループ<br>/aws/lambda/…")]
  L -- トレース --> X["X-Ray"]
  CW --> S["5分の窓"] & LW["1時間の窓"]
  S & LW --> C{"複合アラーム<br>AND"}
  C --> SNS["SNS<br>（メールなどを足す）"]
```

## 仕組みを知ろう

### 1. どこで測るか

| 測る所 | 分かること | 分からないこと |
|---|---|---|
| API Gateway のメトリクス・アクセスログ | お客さまが受け取った状態コードと待ち時間 | 失敗の中身（なぜ失敗したか） |
| Lambda のログ | 失敗の中身（エラーの種類・版・クーポン） | Lambda まで届かなかった失敗 |
| X-Ray のトレース | 1件ごとの、どこで時間がかかったか | 全体の割合 |

SLIは、お客さまに近い**API Gatewayのメトリクス**で測ります。原因はLambdaのログで探します。この実験では、Lambdaまで届かなかった失敗が、本当に起きました。

### 2. 燃え方のアラームを、メトリクスの計算で作る

CloudWatchのアラームは、メトリクスの計算（metric math）の結果を見張れます。

```text
ratio = IF(requests > 0, errors / requests, 0)
しきい値 = 14.4 × (1 - 0.995) = 0.072
```

`errors`は`5xx`の合計、`requests`は`Count`の合計です。件数が0のとき割り算にならないよう、`IF`で0にします。期間（period）を300秒にしたものが短い窓、3600秒にしたものが長い窓です。2つのアラームを、**複合アラーム**の`ALARM(短い) AND ALARM(長い)`でまとめ、それだけをSNSに通知します。

### 3. HTTP APIのルートごとのメトリクス

ステージで`detailed_metrics_enabled`を有効にすると、ルートごとのメトリクスが出ます。このとき次元は`Route`ではなく、<strong><code>Method</code>と<code>Resource</code></strong>でした（`POST`と`/checkout`）。

```bash
aws cloudwatch list-metrics --namespace AWS/ApiGateway --metric-name Count \
  --query "Metrics[].Dimensions"
```

この教材では、最初に`Route`で書いて、アラームが「データなし」のままでした。メトリクスの名前と次元は、思い込みで書かず、`list-metrics`で確かめます。

### 4. ロググループは先に作る

Lambdaは、ロググループがなければ自分で作ります。そのときの保存期間は「ずっと」です。Terraformで先に作り、保存期間（ここでは7日）を決めます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>複合アラーム | ほかのアラームの状態を、AND・ORで組み合わせたアラーム |
| ☆メトリクスの計算（metric math） | いくつかのメトリクスから、割合などを計算すること。アラームでも使える |
| ☆Logs Insights | CloudWatch Logs を、項目ごとに絞り込み・集計できる検索の仕組み |
| ☆X-Ray | 1件ごとの処理の流れと時間（トレース）を記録するサービス |
| ☆スロットリング | 上限を超えた呼び出しを断ること。Lambdaでは同時実行数の上限で起きる |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、APIを見張るCloudWatchのアラームとダッシュボードを作ります。アラームには、どのAPIのどのメソッドを見張るかを、次元（`ApiId`・`Stage`・`Method`・`Resource`）で書きます。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | マップを1つにまとめる（`merge`） | アラームの次元で、共通の`ApiId`・`Stage`に、メソッドとリソースを足す |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/11-ops
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/11-ops
```

**目的：** アラームはいくつもありますが、`ApiId`と`Stage`はどれも同じです。共通の部分を1つのマップにしておき、アラームごとにちがう部分だけを足します。

`merge(マップ, マップ)`は、マップを1つにまとめる関数です。同じキーがあると、後ろのマップの値が勝ちます。設計では、APIの共通の次元（`ApiId`と`Stage`）に、メソッドとリソースを足して、アラームごとの次元を作ります。

```console
$ terraform console
> merge({ ApiId = "abc123", Stage = "$default" }, { Method = "POST", Resource = "/checkout" })
{
  "ApiId" = "abc123"
  "Method" = "POST"
  "Resource" = "/checkout"
  "Stage" = "$default"
}
> merge({ a = 1, b = 2 }, { b = 9 })
{
  "a" = 1
  "b" = 9
}
> exit
```

## 自分で書いてみよう　`CA01-OPS-002-H1`

**作るファイル：** `aws/11-ops/02-cloudwatch/infra/`

<!-- design:aws/11-ops/02-cloudwatch/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（aws と archive）
    - `providers.tf`（東京、既定のタグ）
    - `backend.tf`（キー`11-ops/monitoring.tfstate`）
    - `variables.tf`（SLO・燃え方・待ち時間の目安・版・演習のスイッチ）
2. `api.tf`：
    - `archive_file`で`../../app`をzipにする
    - Lambdaのロール（ログの基本の権限と、X-Rayに書く権限）
    - ロググループ`/aws/lambda/uitho-kodama-api`（7日）を先に作る
    - Lambda（Python 3.13、256MB、10秒）。環境変数`RELEASE`・`FAULT_RATE`・`SLOW_MS`、`tracing_config`は`Active`
    - HTTP API、Lambdaの統合（ペイロード2.0）、ルート`GET /products`・`POST /checkout`・`GET /health`
    - ステージ`$default`：ルートごとのメトリクスを有効に。アクセスログ（requestId・route・status・latency）をロググループ`/uitho/kodama/api-access`（7日）へ
3. `monitoring.tf`：
    - SNSトピック`uitho-kodama-alerts`
    - 燃え方のアラーム2つ（`for_each`で短い窓300秒・長い窓3600秒）。`POST /checkout`の`5xx ÷ Count`が、`14.4 × (1 - SLO)`を超えたら
    - 複合アラーム：2つがANDのときだけ、SNSに通知する。説明にランブックの場所を書く
    - 商品の一覧の`Latency`のp95が800msを超えたら（5分）
    - ダッシュボード：注文の件数と5xx、p95、アラームの状態、Logs Insightsで失敗の内訳（版・クーポン・エラー）
<!-- /design -->

<!-- design:aws/11-ops/02-cloudwatch/switch.sh -->
**`switch.sh`の設計**

1. `FAULT_RATE`・`SLOW_MS`・（省略できる）`RELEASE`を受け取る。
2. `aws lambda update-function-configuration`で、Lambdaの環境変数をその3つにする。
3. 終わったら`terraform apply`で元に戻す、と書いておく。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-OPS-002-H1
cd aws/11-ops/02-cloudwatch/infra
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply                      # 約20秒
U=$(terraform output -raw url)
curl $U/products
```

作った直後の数十秒は、`{"message":"Not Found"}`の返ることがあります。少し待ってから、もう一度試します。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`traffic.py`に、APIに本物のお客さんのような通信を送り続けるプログラムを書きます。アラームが本当に鳴るかを、この通信で確かめます。

- `one`：商品の一覧を見るか、注文するかを決めて1件送る。注文の商品・数・クーポンもでたらめに決める
- `summarize`：種類ごとに、件数・失敗の数・p95をまとめる
- `main`：でたらめな間隔で、決めた秒数だけ送り続ける

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 乱数で、本物らしい通信を作る（`random`） | `one`で送る中身を決め、`main`で送る間隔を決める |

書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 乱数で、本物らしい通信を作る：random

**目的：** 毎回同じ注文を同じ間隔で送るだけでは、本物の通信らしくありません。`one`は、70%は商品の一覧、30%は注文のように、でたらめに選びます。毎回同じ並びにもできるので、結果を見比べやすくなります。

`random`は、乱数（でたらめな値）を作る標準ライブラリです。`random.seed(数)`で始まりを決めると、毎回同じ並びになります（試すときに、結果を見比べやすくするため）。

| 書き方 | 返すもの |
|---|---|
| `random.random()` | 0以上1未満の小数。`< 0.7`なら、70%の確率で`True` |
| `random.choice(リスト)` | リストから1つ |
| `random.randint(最小, 最大)` | 最小以上・最大以下の整数（最大も入る） |
| `random.uniform(最小, 最大)` | 最小以上・最大以下の小数 |
| `random.expovariate(rate)` | 平均が`1 / rate`になる、ばらばらな待ち時間。お客さんが来る間隔のように、ばらつく |

```python title="一般形"
random.expovariate(rate)   # 平均が 1 / rate になる、ばらばらな待ち時間
```

```pycon
>>> import random
>>> random.seed(1)
>>> random.random() < 0.7
True
>>> random.choice(["p001", "p002", "p003"])
'p001'
>>> random.randint(1, 3)
2
>>> waits = [random.expovariate(5) for _ in range(10000)]
>>> round(sum(waits) / len(waits), 2)
0.2
>>> round(min(waits), 3), round(max(waits), 2)
(0.0, 2.35)
```

`expovariate(5)`は、平均で0.2秒（1秒に5回）ですが、すぐ次が来ることも、長く空くこともあります。決まった間隔で送るより、本物の通信に近くなります。

試し終わったら、`exit()`で対話モードを終わります。

## 通信を流して、障害を起こそう　`CA01-OPS-002-H2`

<!-- design:aws/11-ops/02-cloudwatch/traffic.py -->
**`traffic.py`の設計**

1. `one(url)`：1件送り、`(種類, 状態コード, ミリ秒)`を返す。届かなければ状態コード0。
    - 70%は`GET /products`、30%は`POST /checkout`
    - 注文の商品と数はランダム。クーポンは なし60%・SUMMER30%・WELCOME10%
2. `summarize(rows)`：種類ごとに、件数・失敗（5xxと0）・p95（成功したものだけ、20件以上のとき）。
3. `main`：`URL 秒数 [1秒あたりの件数]`。間隔をランダムにして（指数分布）、別のスレッドで送る。1分ごとに`summarize`の結果を1行のJSONで出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/11-ops/02-cloudwatch
python traffic.py $U 3300 5 > traffic.log &      # 55分流す
# 6分後：決済の30%を失敗させる
bash switch.sh 0.3 0
# 25分後：直す
bash switch.sh 0 0
# 10分後：すべての応答を1.2秒遅くする
bash switch.sh 0 1200
# 10分後：戻す
bash switch.sh 0 0
```

アラームの状態は、コンソールの「CloudWatch」→「アラーム」か、次のコマンドで見ます。

```bash
aws cloudwatch describe-alarm-history --alarm-name uitho-kodama-checkout-burn-short \
  --history-item-type StateUpdate --query "AlarmHistoryItems[].[Timestamp,HistorySummary]" --output text
```

### 決済の30%を失敗させたとき

この教材で測った結果です。

| アラーム | 失敗を起こしてから鳴るまで | 直してから止まるまで |
|---|---|---|
| 短い窓（5分） | 115秒 | 294秒 |
| 長い窓（1時間） | 173秒 | 約48分 |
| 起こすアラーム（両方のAND） | 約180秒 | 約300秒 |

長い窓が3分で鳴ったのは、APIを作ったばかりで、1時間の窓の中の件数がまだ少なかったからです。ずっと動いているAPIで、失敗が30%なら、計算では約14分かかります（0.072 ÷ 0.3 × 60分）。03で、1時間以上ふだんの通信を流してから測り直します。

直したあと、長い窓のアラームは約48分も鳴り続けました。1時間の平均が下がるまで時間がかかるからです。それでも、短い窓が5分で戻ったので、起こすアラームは止まりました。**2つの窓を使う理由が、ここに出ています。**

### 遅くしたとき

| 項目 | 結果 |
|---|---|
| 商品の一覧のp95のアラーム | 遅くしてから83秒で鳴り、戻してから322秒で止まった |
| p95 | 一覧 約85ms → 1,349ms、注文 約185ms → 1,388ms |
| 失敗 | 10分で、一覧に45件・注文に18件の**503**が出た |

遅くしただけなのに、失敗が出ました。Lambdaのメトリクスを見ると、同時実行数（`ConcurrentExecutions`）が10に張り付き、`Throttles`が1分に6〜19件ありました。このアカウントの同時実行数の上限は10です。1秒に5件 × 1.3秒 ＝ 平均6.5件が同時に動き、波があると10を超えます。あふれた呼び出しを、API Gatewayが503で返しました。

```bash
aws cloudwatch get-metric-statistics --namespace AWS/Lambda --metric-name Throttles \
  --dimensions Name=FunctionName,Value=uitho-kodama-api --statistics Sum --period 60 \
  --start-time $(date -u -v-15M +%Y-%m-%dT%H:%M:%SZ) --end-time $(date -u +%Y-%m-%dT%H:%M:%SZ)
```

`date -v-15M`はmacOSの書き方です。Linuxでは`date -u -d '15 minutes ago' +%Y-%m-%dT%H:%M:%SZ`にします。

この503は、**Lambdaのログには1件も残らず**、API Gatewayのアクセスログにだけ残っていました。Lambdaまで届いていないからです。Lambdaのエラーの数でSLIを測っていたら、この失敗は見えませんでした。

!!! note "同時実行数の上限"

    新しいAWSアカウントでは、Lambdaの同時実行数の上限が小さいことがあります。`aws lambda get-account-settings`の`ConcurrentExecutions`で確かめられます。セールのように通信が増えるときは、前もって「Service Quotas」から引き上げを申請します。

### Logs Insightsで失敗の内訳を見る

コンソールの「CloudWatch」→「Logs Insights」で、ロググループ`/aws/lambda/uitho-kodama-api`を選び、次のクエリを動かします。

```text
filter level = "ERROR"
| stats count(*) as n by release, coupon, error
| sort n desc
```

| n | release | coupon | error |
|---|---|---|---|
| 166 | 2027.07.1 | - | PaymentError: payment provider timeout |
| 90 | 2027.07.1 | SUMMER | PaymentError: payment provider timeout |
| 25 | 2027.07.1 | WELCOME | PaymentError: payment provider timeout |

失敗は、クーポンのあるなしにかかわらず、同じ割合で出ています。新しい版やクーポンの問題ではなく、決済サービスの問題だと分かります。アプリが1行のJSONでログを出しているので、`release`や`coupon`をそのまま項目として数えられます。

### X-Rayで遅い呼び出しを見つける

コンソールの「CloudWatch」→「X-Ray のトレース」→「トレース」で、次の条件で絞り込みます。

```text
service("uitho-kodama-api") AND duration > 1
```

遅くしていた5分間で、1秒を超える呼び出しが1,211件見つかりました。1件を開くと、Lambdaの中でどれだけ時間がかかったかが分かります。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-OPS-002-H2
```

<!-- design:aws/11-ops/02-cloudwatch/results.yml -->
**`results.yml`の設計**

1. `traffic`：1分あたりの注文の件数、ふだんのp95。
2. `fast_burn`：
    - 鳴るまでの秒数：`short_alarm_seconds`・`long_alarm_seconds`・`page_seconds`
    - 止まるまでの秒数：`ok_seconds`（起こすアラーム）・`long_ok_seconds`（長い窓）
3. `latency`：`alarm_seconds`・`ok_seconds`・`p95_ms`・`side_effect`（遅くしたときに起きたこと）・`where_seen`。
4. `xray`：遅い呼び出しの数。
5. `logs_insights`：`query`と`result`。
6. `observations`：気づいたこと（2つ以上）。
<!-- /design -->

!!! question "考えてみよう　`CA01-OPS-002-Q1`"

    遠野さんは「Lambdaのエラーの数（`Errors`）でアラームを作れば、十分ではないですか」と言いました。

    - この実験の結果を使って、それでは足りない理由を説明してください。
    - 逆に、Lambdaの`Errors`や`Throttles`は、何に使いますか。

!!! question "考えてみよう　`CA01-OPS-002-Q2`"

    セールでは、通信が10倍になります。

    - この実験と同じ設定のままセールを迎えると、何が起きそうですか。
    - セールの前に、何を確かめ、何を変えますか（同時実行数・アラーム・費用）。

## Claudeと答え合わせしよう

```text
CA01-OPS-002-H2
results.yml を見て、遠野さんに「この見張り方なら、去年のセールの2時間に何分で気づけたか」を説明する文を一緒に考えてください。
```

!!! essential "ここが大事"

    - SLIは入口（API Gateway）で測る。Lambdaまで届かない失敗がある
    - 燃え方のアラームは、短い窓と長い窓の複合アラームにする。鳴るのが速く、直れば止まる
    - 遅さは、同時実行数の上限を通して失敗に変わる。上限は前もって確かめる
    - メトリクスの次元は、`list-metrics`で確かめてから書く

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| アラームがずっと「データなし」 | 次元の名前と値が、`list-metrics`の結果と合っているか（`Method`・`Resource`） |
| `curl`で`{"message":"Not Found"}` | 作った直後なら、数十秒待つ。ルートのパスが合っているか |
| Logs Insightsで`release`が出てこない | ログが1行のJSONになっているか。`print(json.dumps(...))`で出しているか |
| `switch.sh`のあと、`terraform apply`で変更が出る | 演習で環境変数を変えたため。`apply`で元に戻してよい |

## 片付け

03でも同じものを使います。続けて03に進むときは、03の最後に消します。ここで終えるときは、次のように消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/11-ops/02-cloudwatch/infra
terraform destroy
```

!!! next "次のレッスン"

    次は、障害対応の演習です。夜中に新しい版を出したら、起こすアラームが鳴った、という場面で、ランブックに沿って原因を探し、戻し、ポストモーテムを書きます。
