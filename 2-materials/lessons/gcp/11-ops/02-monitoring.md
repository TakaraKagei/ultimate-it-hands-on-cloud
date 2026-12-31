---
id: CG01-OPS-002
title: Cloud Monitoringで見張る：SLO・燃え方のアラート・稼働時間チェック・ログ
level: クラウド
area: 監視と障害対応
required: true
time_min: 180
cost: 約20円（Cloud Run・Cloud Build・ログを1時間ほど。ほとんど無料枠に収まる）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Concepts in service monitoring（Cloud Monitoring）"
    url: "https://cloud.google.com/stackdriver/docs/solutions/slo-monitoring"
  - title: "Alerting on your burn rate"
    url: "https://cloud.google.com/stackdriver/docs/solutions/slo-monitoring/alerting-on-budget-burn-rate"
  - title: "Log-based metrics overview"
    url: "https://docs.cloud.google.com/logging/docs/logs-based-metrics"
  - title: "Cloud Run：Known issues（予約されたパス）"
    url: "https://cloud.google.com/run/docs/known-issues"
  - title: "Google Cloud Observability pricing"
    url: "https://cloud.google.com/products/observability/pricing"
---

# Cloud Monitoringで見張る：SLO・燃え方のアラート・稼働時間チェック・ログ

## このページでできるようになること

- Cloud Runのリクエストのログから、注文の件数と失敗を数えるメトリクスを作れる
- 01のSLOを、Cloud MonitoringのSLOと、2つの窓の燃え方のアラートにできる
- わざと障害を起こし、燃え方がしきい値を超えるまでと、戻るまでの時間を測れる
- ログを絞り込んで失敗の内訳を数え、稼働時間チェックで外から届くかを確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/11-ops/app/` | 最初からある（こだまECのAPIとDockerfile） |
| `gcp/11-ops/02-monitoring/infra/` | 自分で作る（`CG01-OPS-002-H1`） |
| `gcp/11-ops/02-monitoring/traffic.py`・`results.yml` | 自分で作る（`CG01-OPS-002-H2`） |
| `gcp/11-ops/02-monitoring/setup.sh`・`teardown.sh`・`switch.sh` | 自分で作る（作る・消す・演習のスイッチ。チェックはなし） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約20円。Cloud Run・Cloud Build・ログは、この量ならほとんど無料枠に収まる |
| かかる時間 | 書くのに約1時間、実験に約1時間（通信を流しながら待つ） |
| 必要なもの | gcloud・Terraform。Pythonの標準ライブラリだけ（`traffic.py`）。手元のDockerは要らない（Cloud Buildで作る） |
| 作るもの | Cloud Run`uitho-kodama-api`、Artifact Registry`uitho-kodama`、ログのメトリクス3つ、サービスとSLO、アラート3つ、稼働時間チェック、ダッシュボード、Pub/Subトピック。ラベル`project=uitho-cloud` |

!!! mydiagram "今回作るアーキテクチャ"

    11章の最初のレッスンで描いた自分の構成図（`gcp/11-ops/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（Cloud Run・ログのメトリクス・SLO・アラート・稼働時間チェック）です
    - 図のアラートに、どの窓（1時間と5分・3日と6時間）で見るかを書きこもう

## 案件の場面

!!! case "本当に鳴るか、鳴りすぎないか"

    **先輩 真壁さん：** 01の設計を、Cloud Monitoringで作ろう。作ったら、わざと決済を失敗させて、何分で鳴るかを測る。
    **エンジニア 遠野さん：** 直したあと、いつまでも鳴り続けるのは困ります。
    **真壁さん：** それも測ろう。遅くしたときにどうなるかも、試しておきたい。

## まずイメージをつかもう

!!! analogy "例えると"

    2つの窓のアラートは、**煙と熱の両方を見る火災報知器**です。

    - 短い窓（5分）は煙のセンサー。すぐ反応するが、料理の湯気でも鳴る
    - 長い窓（1時間）は熱のセンサー。本当の火事でないと上がらないが、火が消えても、しばらく熱が残る
    - 両方が反応したときだけ、ベルを鳴らす（条件をANDでまとめる）。湯気では鳴らず、火が消えれば煙が引いて止まる

    **例えが合わないところ：** 本物の報知器は場所ごとに付けますが、ここでは同じ「注文の失敗の割合」を、時間の長さを変えて2回見ています。

```mermaid
flowchart LR
  T["traffic.py<br>1秒に約5件"] --> R["Cloud Run<br>uitho-kodama-api"]
  R -- "リクエストのログ<br>（状態コード・時間）" --> L[("Cloud Logging")]
  R -- "アプリのログ<br>（版・クーポン・エラー）" --> L
  L -- ログのメトリクス --> M["件数・失敗・待ち時間"]
  M --> SLO["SLO 99.5%"]
  SLO --> B1["燃え方 5分"] & B2["燃え方 1時間"]
  B1 & B2 --> A{"アラート<br>AND"}
  U["稼働時間チェック<br>外から /health"] --> A2["アラート"]
  A & A2 --> P["Pub/Sub<br>（メールなどを足す）"]
```

## 仕組みを知ろう

### 1. どこで測るか

| 測る所 | 分かること | 分からないこと |
|---|---|---|
| Cloud Runのリクエストのログ | お客さまが受け取った状態コードと待ち時間 | 失敗の中身 |
| アプリのログ（`jsonPayload`） | 失敗の中身（エラーの種類・版・クーポン） | アプリまで届かなかった失敗 |
| 稼働時間チェック | 外から届くか | 中で何が起きているか |

SLIは、お客さまに近い**Cloud Runのリクエストのログ**で測ります。Cloud Runが入口で残すログ（`run.googleapis.com/requests`）なので、アプリまで届かなかった失敗も数えられます。原因は、アプリのログで探します。

### 2. ログからメトリクスを作る

ログのメトリクス（log-based metrics）は、絞り込みに合うログを数えて、メトリクスにします。

| メトリクス | 数えるもの |
|---|---|
| `uitho_kodama_checkout_total` | `POST`で、URLが`/checkout`で終わるリクエストのログ |
| `uitho_kodama_checkout_bad` | そのうち`httpRequest.status>=500`のもの |
| `uitho_kodama_products_latency` | 商品の一覧の待ち時間（`httpRequest.latency`を取り出し、分布にする） |

作ってから使えるまで、少し時間がかかります。この教材では、メトリクスを作った直後にSLOを作ろうとして、「メトリクスが見つからない」と失敗しました。通信を流して数分待ち、もう一度`apply`すると作れました。

### 3. SLOと燃え方のアラート

Cloud Monitoringでは、**サービス**を作り、その中に**SLO**を作ります。SLOは「よい件数 ÷ 全部の件数」で測ります（`request_based_sli`の`good_total_ratio`）。ここでは、失敗の数（`bad`）と全部の数（`total`）を渡します。

燃え方は、アラートの条件で`select_slo_burn_rate`を使うと、そのまま取り出せます。

```text
select_slo_burn_rate("SLOの名前", "3600s") > 14.4   ← 長い窓
select_slo_burn_rate("SLOの名前", "300s")  > 14.4   ← 短い窓
combiner = "AND"
```

AWSのように割合を自分で計算しなくても、SLOから燃え方が出てきます。

### 4. 稼働時間チェックと、予約されたパス

稼働時間チェック（uptime check）は、世界の何か所かから、決まった間隔でURLを呼びます。

この教材では、最初にパスを`/healthz`にしました。すると、APIは動いているのに、すべての場所から失敗と判定され、アラートが鳴りました。`curl`で呼ぶと404で、アプリのログには何も残っていません。Cloud Runでは、`z`で終わるパスの一部が予約されていて、アプリに届かないためです。パスを`/health`に変えると、200が返りました。公式ドキュメントも、`z`で終わるパスはすべて避けるよう勧めています。

### 5. 通知はPub/Subへ

アラートの通知先（通知チャネル）にPub/Subを使うと、通知を手元のプログラムで読めます。メールなどは、各自で通知チャネルを足します。

Pub/Subに送るのは、Cloud Monitoringの通知用のサービスアカウントです。このアカウントは、**最初のPub/Subの通知チャネルを作ったときにできます**。その前に権限を付けようとして、「アカウントがない」と失敗しました。権限は`depends_on`で、通知チャネルのあとに付けます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ログのメトリクス | ログを数えて作るメトリクス。件数や、値の分布を作れる |
| ☆サービス（Cloud Monitoring） | SLOをまとめる入れ物。ここでは「こだまEC」 |
| ☆`select_slo_burn_rate` | SLOの燃え方を、指定した窓で取り出す、アラートの条件の書き方 |
| ☆稼働時間チェック | 外の何か所かから、URLを定期的に呼んで、届くかを確かめる仕組み |
| ☆通知チャネル | アラートの送り先（Pub/Sub・メールなど） |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、Cloud RunのAPIと、それを見張るCloud Monitoringの仕組みを作ります。

- `api.tf`：Cloud Runのサービスを作る。演習で環境変数を変えるので、Terraformが元へ戻さないようにする
- `monitoring.tf`：ログのメトリクス、SLO、アラート、稼働時間チェック、ダッシュボードを作る
- `notify.tf`：アラートの知らせを受けるPub/Subのトピックを作る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | join と trimprefix | `monitoring.tf`で、ログの絞り込みの条件をつなぎ、稼働時間チェックのホスト名を作る |
| 2 | for式：リストの1つ1つを、別の値に変える | `monitoring.tf`のダッシュボードで、2つの指標からグラフの線を作る |
| 3 | lifecycle の ignore_changes：あとから変わる値を、元に戻さない | `api.tf`のCloud Runの環境変数 |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/11-ops
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/11-ops
```

### 1. join と trimprefix

**目的：** ログのメトリクスの絞り込みは、条件がいくつも`AND`でつながった長い文字列です。1行に1つずつ書いてからつなぐと、読みやすくなります。また、稼働時間チェックには、URLから`https://`を取ったホスト名を渡します。

`join(区切り, リスト)`は、リストの要素を区切りでつないだ1つの文字列にします。ログの絞り込みの条件を、1行ずつ読みやすく書いてから、`" AND "`でつなぎます。`trimprefix(文字列, 頭)`は、文字列の頭が決まった文字なら、それを取り除きます。

```console
$ terraform console
> join(" AND ", ["resource.type=\"cloud_run_revision\"", "severity>=ERROR"])
"resource.type=\"cloud_run_revision\" AND severity>=ERROR"
> trimprefix("https://uitho-api-xxxx.a.run.app", "https://")
"uitho-api-xxxx.a.run.app"
> exit
```

### 2. for式：リストの1つ1つを、別の値に変える

**目的：** ダッシュボードのJSONでは、注文の件数と失敗のように、同じ形のグラフの線を指標ごとに書きます。指標のリストから、線の設定を作ります。

`[for 名前 in リスト : 式]`は、リストの要素を1つずつ取り出して、式の値を並べたリストを作ります（Pythonのリスト内包表記と同じ考え方です）。式には、マップも書けます。ダッシュボードのJSONでは、2つの指標から、グラフの線を2本作ります。

```console
$ terraform console
> [for m in ["checkout_total", "checkout_bad"] : "logging.googleapis.com/user/${m}"]
[
  "logging.googleapis.com/user/checkout_total",
  "logging.googleapis.com/user/checkout_bad",
]
> [for m in ["checkout_total", "checkout_bad"] : { metric = m, plotType = "LINE" }]
[
  {
    "metric" = "checkout_total"
    "plotType" = "LINE"
  },
  {
    "metric" = "checkout_bad"
    "plotType" = "LINE"
  },
]
> exit
```

これを`jsonencode`（00章）に渡すと、ダッシュボードのJSONになります。

### 3. lifecycle の ignore_changes：あとから変わる値を、元に戻さない

**目的：** 演習では、`gcloud`でCloud Runの環境変数を変えて、遅い状態や失敗の多い状態を作ります。次の`apply`で、Terraformがそれを元へ戻さないようにします。

`lifecycle { ignore_changes = [引数] }`と書くと、その引数がクラウドの側で変わっても、Terraformは元に戻そうとしません。演習では、環境変数を`gcloud`で切り替えて、遅い状態を作ります。書かないと、`apply`のたびにTerraformが元に戻します。

中のブロックは、`template[0].containers[0].env`のように、番号を付けて指します（ブロックはリストとして扱われ、1つ目が`[0]`です）。

## 自分で書いてみよう　`CG01-OPS-002-H1`

**作るファイル：** `gcp/11-ops/02-monitoring/infra/`

<!-- design:gcp/11-ops/02-monitoring/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（google）
    - `providers.tf`（東京、既定のラベル）
    - `backend.tf`（GCSのバケット、prefix`11-ops`）
    - `variables.tf`（プロジェクト・イメージ・SLO・燃え方・待ち時間の目安）
2. `api.tf`：
    - Cloud Run`uitho-kodama-api`（最大3台、CPU1・メモリ512MB、環境変数`RELEASE`・`FAULT_RATE`・`SLOW_MS`）
    - 演習で環境変数を変えるので、`lifecycle`の`ignore_changes`に入れる
    - だれでも呼べるようにする（`allUsers`に`roles/run.invoker`）
3. `monitoring.tf`：
    - ログのメトリクス3つ（注文の件数・注文の失敗・商品の一覧の待ち時間）
    - サービス`uitho-kodama-ec`と、SLO（注文の可用性99.5%・28日）
    - アラート：1時間と5分の燃え方が14.4を超えたら（AND）。説明にランブックの場所を書く
    - アラート：商品の一覧のp95が0.8秒を超えたら（5分）
    - 稼働時間チェック`/health`（1分ごと）
    - ダッシュボード：注文の件数と失敗、燃え方、p95、失敗のログ
4. `notify.tf`：
    - Pub/Subトピック`uitho-kodama-alerts`と、読むためのサブスクリプション
    - 通知チャネル（Pub/Sub）と、通知用のサービスアカウントに送る権限（`depends_on`で通知チャネルのあと）
    - 稼働時間チェックが失敗したら知らせるアラート
<!-- /design -->

<!-- design:gcp/11-ops/02-monitoring/setup.sh -->
**`setup.sh`の設計**

1. 使うAPIを有効にする（Cloud Run・Artifact Registry・Cloud Build・Monitoring・Logging）。
2. Artifact Registry`uitho-kodama`がなければ作り、`gcloud builds submit ../app`でイメージを作る。
3. `terraform apply`に、プロジェクトとイメージを渡す。最後にURLを出す。
<!-- /design -->

<!-- design:gcp/11-ops/02-monitoring/switch.sh -->
**`switch.sh`の設計**

1. 失敗の割合・遅くするミリ秒・（省略できる）版を受け取る。
2. `gcloud run services update --update-env-vars`で、環境変数を変える（新しいリビジョンが出る）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-OPS-002-H1
cd gcp/11-ops/02-monitoring
TFSTATE=状態を置くバケット bash setup.sh       # 3〜5分
U=$(terraform -chdir=infra output -raw url)
curl $U/products
```

初めての`apply`で、SLOやアラートの作成が「メトリクスが見つからない」で失敗することがあります。そのときは、下の`traffic.py`を数分流してから、もう一度`setup.sh`を動かします。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`traffic.py`に、APIに本物のお客さんのような通信を送り続けるプログラムを書きます。アラートが本当に鳴るかを、この通信で確かめます。

- `one`：商品の一覧を見るか、注文するかを決めて1件送る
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

**目的：** 毎回同じ注文を同じ間隔で送るだけでは、本物の通信らしくありません。`one`は、送る中身をでたらめに選びます。毎回同じ並びにもできるので、結果を見比べやすくなります。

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

## 通信を流して、障害を起こそう　`CG01-OPS-002-H2`

<!-- design:gcp/11-ops/02-monitoring/traffic.py -->
**`traffic.py`の設計**

1. `one(url)`：1件送り、`(種類, 状態コード, ミリ秒)`を返す。届かなければ状態コード0。
    - 70%は`GET /products`、30%は`POST /checkout`
    - 注文の商品と数はランダム。クーポンは なし60%・SUMMER30%・WELCOME10%
2. `summarize(rows)`：種類ごとに、件数・失敗（5xxと0）・p95（成功したものだけ、20件以上のとき）。
3. `main`：`URL 秒数 [1秒あたりの件数]`。間隔をランダムにして、別のスレッドで送る。1分ごとに結果を1行のJSONで出す。
<!-- /design -->

```bash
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

アラートの様子は、コンソールの「Monitoring」→「アラート」で見ます。Pub/Subに届いた通知は、次のコマンドで読めます。`value(message.data)`で出すと、本文（JSON）がそのまま読めます。

```bash
gcloud pubsub subscriptions pull uitho-kodama-alerts-read --auto-ack --limit=10 \
  --format="value(message.data)"
```

`--format=json`で出すと、本文はbase64で符号化されています。この教材では、そのことを知らずに読もうとして失敗し、最初の通知の記録をなくしました。

### 決済の30%を失敗させたとき

この教材で測った、燃え方の1分ごとの値です（「Monitoring」→「SLO」の画面、または`select_slo_burn_rate`で読めます）。

| 時刻（失敗を起こしてから） | 5分の窓 | 1時間の窓 |
|---|---|---|
| 約1分 | 15.5 | 7.1 |
| 約3分 | 43.0 | 17.2 |
| 約15分 | 64.5 | 38.1 |
| 直してから約4分 | 10.0 | 38.9 |
| 直してから約20分 | 0 | 28.7 |

- 両方が14.4を超え、アラートの条件を満たしたのは、失敗を起こしてから**約3分**でした
- 1時間の窓が早く超えたのは、サービスを作ったばかりで、窓の中の件数が少なかったからです。ずっと動いているサービスなら、失敗30%で約14分かかります。03で、1時間以上ふだんの通信を流してから測り直します
- 直したあと、1時間の窓は40近くから、ゆっくりしか下がりませんでした。5分の窓が約4分で14.4を下回ったので、ANDの条件は外れました。**2つの窓を使う理由が、ここに出ています**

### 遅くしたとき

| 項目 | 結果 |
|---|---|
| 商品の一覧のp95 | 約75ms → 約1,290ms。ログのメトリクスの値は、1分後に1.53秒になった |
| アラート | 遅くしてから約1分で、条件（0.8秒）を超えた |
| 失敗 | **0件**。Cloud Runは1台のまま |

ログのメトリクスのp95（1.53秒）が、実際（約1.29秒）より大きいのは、値を区切り（バケット）ごとに数えるからです。区切りは、0.01秒から1.4倍ずつ広げています。しきい値の近くでは、この粗さに気をつけます。

遅くしても失敗が出なかったのは、Cloud Runの1台が、同時に多くの要求を受けられるからです（TerraformやCLIで作ると、既定でvCPU1つあたり80件まで）。同じことをAWSのLambdaで試すと、1回の呼び出しが1件しか受けず、同時実行数の上限に当たって503が出ました。**同時に受けられる数の仕組みが違うと、遅さの影響も違います。**

### ログで失敗の内訳を見る

コンソールの「Logging」→「ログ エクスプローラ」で、次の絞り込みを使います。コマンドなら`gcloud logging read`です。

```text
resource.type="cloud_run_revision"
resource.labels.service_name="uitho-kodama-api"
severity>=ERROR
jsonPayload.error:*
```

右の「フィールド」で`jsonPayload.coupon`を開くと、値ごとの件数が出ます。この教材では、手元で数えました。

| 件数 | release | coupon | error |
|---|---|---|---|
| 399 | 2027.07.1 | - | PaymentError: payment provider timeout |
| 218 | 2027.07.1 | SUMMER | PaymentError: payment provider timeout |
| 63 | 2027.07.1 | WELCOME | PaymentError: payment provider timeout |

失敗は、クーポンのあるなしにかかわらず、同じ割合で出ています。新しい版やクーポンの問題ではなく、決済サービスの問題だと分かります。アプリが1行のJSONでログを出しているので、Cloud Loggingが`jsonPayload`の項目として読みます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-OPS-002-H2
```

<!-- design:gcp/11-ops/02-monitoring/results.yml -->
**`results.yml`の設計**

1. `traffic`：1分あたりの注文の件数、ふだんのp95。
2. `fast_burn`：
    - 超えるまでの秒数：`short_alarm_seconds`・`long_alarm_seconds`・`page_seconds`
    - 戻るまでの秒数：`ok_seconds`（5分の窓が14.4を下回るまで）
3. `latency`：`alarm_seconds`・`p95_ms`・`errors`（遅くしたときの失敗の数）。
4. `logs`：`filter`（失敗の内訳を出した絞り込み）と`result`。
5. `observations`：気づいたこと（2つ以上）。
<!-- /design -->

!!! question "考えてみよう　`CG01-OPS-002-Q1`"

    遠野さんは「アプリのエラーのログ（`severity>=ERROR`）の数でアラートを作れば、十分ではないですか」と言いました。

    - SLIをCloud Runのリクエストのログで測る理由を、説明してください。
    - 逆に、アプリのエラーのログは、何に使いますか。

!!! question "考えてみよう　`CG01-OPS-002-Q2`"

    セールでは、通信が10倍になります。

    - この実験と同じ設定のままセールを迎えると、何が起きそうですか（最大3台・1台80件）。
    - セールの前に、何を確かめ、何を変えますか（台数・アラート・ログの費用）。

## Claudeと答え合わせしよう

```text
CG01-OPS-002-H2
results.yml を見て、遠野さんに「この見張り方なら、去年のセールの2時間に何分で気づけたか」を説明する文を一緒に考えてください。
```

!!! essential "ここが大事"

    - SLIは入口（Cloud Runのリクエストのログ）で測る。アプリまで届かない失敗がある
    - 燃え方のアラートは、短い窓と長い窓をANDでまとめる。鳴るのが速く、直れば止まる
    - ログのメトリクスは、使えるまで時間がかかり、値は区切りごとに粗くなる
    - 稼働時間チェックのパスは、実際に外から`curl`で確かめる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| SLOやアラートの作成で「メトリクスが見つからない」 | 通信を流して数分待ち、もう一度`apply`する |
| 通知用のサービスアカウントへの権限で「アカウントがない」 | 通知チャネルを先に作る（`depends_on`） |
| 稼働時間チェックが、すべての場所で失敗 | パスが`/healthz`なら`/health`に。`curl`で200が返るか |
| `switch.sh`のあと、`terraform apply`で環境変数が戻らない | `ignore_changes`にしているため。戻すときは`switch.sh 0 0` |

## 片付け

03でも同じものを使います。続けて03に進むときは、03の最後に消します。ここで終えるときは、次のように消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/11-ops/02-monitoring
bash teardown.sh
```

!!! next "次のレッスン"

    次は、障害対応の演習です。夜中に新しい版を出したら、燃え方のアラートが鳴った、という場面で、ランブックに沿って原因を探し、戻し、ポストモーテムを書きます。
