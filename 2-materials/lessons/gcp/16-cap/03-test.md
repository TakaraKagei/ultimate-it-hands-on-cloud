---
id: CG01-CAP-003
title: 負荷と障害を試す：枠の取り合い、トランザクションのやり直し、設定のずれ、データの戻し方
level: クラウド
area: 総合プロジェクト
required: true
time_min: 180
cost: 約2円（予約と空きの確認を合わせて約2,000回。cloneで作ったデータベースを30分ほど）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Transactions and batched writes（Firestore）"
    url: "https://docs.cloud.google.com/firestore/native/docs/manage-data/transactions"
  - title: "Firestore point-in-time recovery（PITR）"
    url: "https://cloud.google.com/firestore/docs/pitr"
  - title: "gcloud firestore databases clone"
    url: "https://cloud.google.com/sdk/gcloud/reference/firestore/databases/clone"
  - title: "Create and manage notification channels（Pub/Sub）"
    url: "https://cloud.google.com/monitoring/support/notification-options"
  - title: "Detecting and managing drift with Terraform"
    url: "https://developer.hashicorp.com/terraform/tutorials/state/resource-drift"
---

# 負荷と障害を試す：枠の取り合い、トランザクションのやり直し、設定のずれ、データの戻し方

## このページでできるようになること

- 同じ枠へ一度にたくさん予約を送り、40件を超えないことを確かめられる
- いちばん多いとき（毎秒20件）を続け、95%が1秒以内かを測れる
- 試験で見つかった問題を、ログと数字から原因まで追える
- 設定を壊して、アラートで気づき、コードで戻す練習ができる
- PITRで、データを別のデータベースに戻せる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/16-cap/02-build/` | レッスン02で作ったもの |
| `gcp/16-cap/03-test/loadtest.py` | 自分で作る（`CG01-CAP-003-H1`） |
| `gcp/16-cap/03-test/runbook.yml` | 自分で作る（`CG01-CAP-003-H2`） |

!!! mydiagram "今回作るアーキテクチャ"

    16章の最初のレッスンで描いた自分の構成図（`gcp/16-cap/01-proposal/architecture.drawio`）を開いて、横に置こう。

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
    - 火災報知器が鳴るか、鳴ったらだれが何をするか（アラートと手順書）

    **例えが合わないところ：** 訓練は本物の火を使いませんが、この試験では本当に設定を壊します。壊すのは、教材用に作った自分のリソースだけです。

```mermaid
flowchart LR
  LT["loadtest.py"] -->|"rush：100件を同時に"| API["予約API"]
  LT -->|"peak：毎秒20件を30秒"| API
  API --> R["結果<br>件数・p95・誤り"]
  R --> FIX["直す<br>先に読む・外側でやり直す"]
  BR["設定を壊す"] --> AL["アラート"] --> PL["terraform plan<br>ずれを見つける"] --> AP["apply で戻す"]
```

## 仕組みを知ろう

### 1. 2つの負荷試験

| 試験 | すること | 確かめること |
|---|---|---|
| rush | 同じ日・地区に100件の予約を、何本かで同時に送る | 201がちょうど40件、409が60件。5xxが0件 |
| peak | 空きの確認を、毎秒20件で30秒（600件） | 95%が1秒以内。5xx・429が0件 |

95%の値（p95）は、近い順位の方法で出します。100件なら、速い順に並べて95番目です。`loadtest.py`は、AWS版と同じものを使えます。URLが違うだけです。

### 2. 最初の試験で起きたこと

最初は、同時に8本で送りました。

```text
rush：201 が40件、409 が47件、503 が13件
peak：200 が600件、p95 370ms
```

同時に20本にすると、503は29件に増えました。40件は超えていません。ただし、送り直す人が出ます。

ログ（stderr）を見ると、503のたびに次の行がありました。

```text
{"event": "busy", "error": "ValueError"}
```

ライブラリのトランザクションは、5回やり直しても通らないと`ValueError`になります。同じ枠の文書に、大勢が同時に書こうとしたためです。

### 3. どう直したか

| 直し方 | ねらい |
|---|---|
| トランザクションの前に、枠をふつうに読む。いっぱいなら書かない | 満杯のあとの取り合いをなくす |
| `ValueError`のとき、乱数で少し待ってから、外側で最大6回やり直す | 同時にやり直して、またぶつかるのを避ける |

直したあとは、次のとおりになりました。

```text
8本：rush 201 が40件、409 が60件 / peak 200 が600件、p95 179ms
20本：rush 201 が40件、409 が60件（p95 1002ms）/ peak 200 が200件、p95 132ms
```

20本で同時に送ると、rushのp95は1秒をわずかに超えました。やり直しで待つ分だけ遅くなります。RFPの「95%が1秒以内」はpeakで確かめ、rushは「40件ちょうど・5xxが0件」を確かめます。

### 4. 障害の試験：設定のずれ

わざと、Cloud Runのサービスの環境変数`DATABASE`を、ないデータベースの名前に変えました。9秒で新しいリビジョンができ、空きの確認は500を返し続けました。

アラートを受け取るために、試験の間だけPub/Subの通知チャネルを付けました。メールのアドレスを使わずに、知らせが届いたかを確かめられます。

| できごと | 時間 |
|---|---|
| 5xxのアラートの知らせがPub/Subに届く | 壊してから418秒 |
| `terraform plan`が、`DATABASE`の違いを見つける（終了コード2） | すぐ |
| `terraform apply`で戻す（新しいリビジョン） | 41秒 |

`plan`には、手で付けた通知チャネルの違いも出ました。コードの外で変えたものは、全部見つかります。試験が終わったら、通知チャネルとPub/Subを消します。

### 5. データを戻す：PITRとclone

PITRを有効にしたデータベースは、7日までの1分ごとの時点に戻せます。`gcloud firestore databases clone`で、その時点の**新しいデータベース**ができます。元のデータベースは変わりません。

```bash
gcloud firestore databases clone --source-database=projects/$PJ/databases/uitho-aoba \
  --snapshot-time=2026-12-24T17:53:00Z --destination-database=uitho-aoba-restore
```

コマンドは7秒で返りましたが、できあがるまでに11.7分かかりました。その間に読もうとすると、`Cannot serve requests when the database is undergoing a restore.`になります。

10分前の時点に戻したので、予約は81件でした。元は161件です。戻した時刻のあとに入った80件（負荷試験2回分）は、入っていません。時刻の状態に戻ることを、件数で確かめられました。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆負荷試験 | 本番に近い量や、それより多い量を送って、速さと誤りを測る試験 |
| ☆p95 | 速い順に並べて95%の位置の値。たまに遅いものも見える |
| ☆ドリフト | コードと、実際の設定がずれること |
| ☆通知チャネル | アラートの知らせを送る先（メール・Pub/Subなど） |
| ☆手順書（ランブック） | アラートが鳴ったときに、見ること・することをまとめたもの |

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`loadtest.py`に、予約のAPIに負荷をかけて、売りすぎや遅れがないかを確かめるプログラムを書きます。

- `call`・`summarize`：1回呼んで結果を返す／状態コードごとの件数・p50・p95・誤りの割合をまとめる
- `rush_test`：同じ枠に、たくさんの予約を同時に送る
- `peak_test`：空きの確認を、決めた間隔で送り続ける
- `check`：売りすぎ・売り残し・誤り・遅れを見つける

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 同時に何本も送る（`concurrent.futures`） | `rush_test`で、予約を同時に送る |

書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 同時に何本も送る：concurrent.futures

**目的：** 定員より多く予約を受けてしまう「売りすぎ」は、同時に申し込みが来たときに起きます。`rush_test`は、決めた数の流れで、予約を同時に送ります。

`ThreadPoolExecutor(max_workers=数)`は、スレッド（別の流れ）をいくつか用意しておき、関数を渡すと、空いているスレッドで動かしてくれる仕組みです。

| 書き方 | すること |
|---|---|
| `ex.map(関数, リスト)` | リストの1つずつに関数を当てる。結果は、リストの順に返る |
| `ex.submit(関数, 引数)` | 関数を1つ渡す。すぐに**フューチャー**（あとで結果が入る箱）が返る。`.result()`で結果を待つ |

`with`で使うと、ブロックを出るときに、全部が終わるまで待ちます。

```pycon
>>> import time
>>> from concurrent.futures import ThreadPoolExecutor
>>> def call(n):
...     time.sleep(0.2)
...     return n * 10
...
>>> start = time.time()
>>> with ThreadPoolExecutor(max_workers=5) as ex:
...     results = list(ex.map(call, range(5)))
...
>>> results
[0, 10, 20, 30, 40]
>>> round(time.time() - start, 1)
0.2
>>> with ThreadPoolExecutor(max_workers=2) as ex:
...     futures = [ex.submit(call, n) for n in range(3)]
...
>>> [f.result() for f in futures]
[0, 10, 20]
```

0.2秒かかる呼び出しを5つ、同時に動かしたので、全部で約0.2秒で終わりました（1つずつなら1秒）。

試し終わったら、`exit()`で対話モードを終わります。

## 負荷試験のプログラム　`CG01-CAP-003-H1`

**作るファイル：** `gcp/16-cap/03-test/loadtest.py`

<!-- design:gcp/16-cap/03-test/loadtest.py -->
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
python check.py CG01-CAP-003-H1
```

チェックは、手元に小さな偽物のAPIを立てて確かめます。

## 手順書　`CG01-CAP-003-H2`

**作るファイル：** `gcp/16-cap/03-test/runbook.yml`

<!-- design:gcp/16-cap/03-test/runbook.yml -->
**`runbook.yml`の設計**

1. `system`・`contacts`（1番目と2番目に知らせる人）。
2. `alarms`：アラートのポリシー3つと、ログの`busy`。それぞれ`name`・`means`・`first_check`・`actions`・`escalate_after_min`。
3. `load_test`：`first_try`（最初の試験で分かったこと）・`fixes`・`rush`（`accepted`・`errors`）・`peak`（`rps`・`p95_ms`）。
4. `failure_tests`：設定を壊した試験（`detected_after_s`・`recovered_after_s`）と、cloneの試験（`restore_minutes`）。
5. `procedures`：毎週の枠・`restore`・変更のしかた・`cost_check`。
6. `pre_launch`：稼働の前にすること。アラートの通知チャネル（メール）と、台数・同時実行の確かめを入れる。
<!-- /design -->

```bash
python check.py CG01-CAP-003-H2
```

## 使って確かめよう：試験を動かす

レッスン02のAPIに、負荷をかけます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/16-cap/03-test
U=$(terraform -chdir=../02-build/infra output -raw url)
python loadtest.py --url $U --date 2028-04-06 --area north --n 100 --workers 8 --rps 20 --seconds 30
```

```text
{
 "rush": {"count": 100, "by_status": {"201": 40, "409": 60}, "p50_ms": …, "p95_ms": …, "error_rate": 0.0},
 "peak": {"count": 600, "by_status": {"200": 600}, "p50_ms": …, "p95_ms": 179.4, "error_rate": 0.0},
 "problems": []
}
```

続けて、設定を壊して戻します。

```bash title="一般形"
seq 始め 終わり              # 始めから終わりまでの数を、1行に1つ出す
for 変数 in $(seq 1 60); do コマンド; done   # 60回くり返す
```

```bash
gcloud run services update uitho-aoba --region asia-northeast1 \
  --update-env-vars DATABASE=uitho-aoba-missing --quiet
for i in $(seq 1 60); do curl -s -o /dev/null "$U/slots?date=2028-04-03"; sleep 5; done   # 5分ほど呼び続ける
terraform -chdir=../02-build/infra plan -var project_id=$PJ -detailed-exitcode; echo "exit=$?"
terraform -chdir=../02-build/infra apply -var project_id=$PJ
```

```text
      ~ "DATABASE"         = "uitho-aoba-missing" -> "uitho-aoba"
exit=2
Apply complete! Resources: 0 added, 2 changed, 0 destroyed.
```

試験の間だけ付けた通知チャネルの分も戻したので、2つが変わりました。アラートの状態は、コンソールの「Monitoring」→「アラート」で見られます。

最後に、cloneしたデータベースの件数を、元と比べます。

```bash
SNAP=$(python -c "import datetime as d;t=d.datetime.now(d.UTC)-d.timedelta(minutes=10);print(t.strftime('%Y-%m-%dT%H:%M:00Z'))")
gcloud firestore databases clone --source-database=projects/$PJ/databases/uitho-aoba \
  --snapshot-time=$SNAP --destination-database=uitho-aoba-restore
gcloud firestore operations list --database=uitho-aoba-restore --format="value(metadata.operationState)"   # SUCCESSFUL まで待つ
```

できあがったら、Pythonで`reservations`の件数を数えて比べます。確かめたら、cloneしたデータベースを消します。Terraformの外で作ったので、`destroy`では消えません。

```bash
gcloud firestore databases delete --database=uitho-aoba-restore
```

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| rushで503 | ログに`event=busy`と`ValueError`があるか。先に読むことと、外側のやり直しを入れたか |
| 201が40件より少ない | やり直しが尽きて503になっていないか（`UNDERSOLD`） |
| アラートの知らせが来ない | ポリシーに通知チャネルを付けたか（レッスン02のコードでは付けていない） |
| cloneしたデータベースが読めない | まだ戻している途中。操作が`SUCCESSFUL`になるまで待つ |
| `plan`に、手で付けた通知チャネルの違いが出る | コードの外の変更。コードに入れるか、`apply`で外すかを決める |

!!! question "考えてみよう　`CG01-CAP-003-Q1`"

    負荷試験を、本番と同じプロジェクト・同じデータベースで、本番の稼働後に行ってもよいでしょうか。

!!! question "考えてみよう　`CG01-CAP-003-Q2`"

    `terraform plan`で違いが見つかりました。すぐに`apply`で戻すのがよいときと、戻す前に確かめるべきときを考えてください。

## Claudeと答え合わせしよう

```text
CG01-CAP-003-H2
runbook.yml の pre_launch を見て、抜けているものがないか一緒に確かめてください。
```

!!! essential "ここが大事"

    - rushで「ちょうど40件」、peakで「p95が1秒以内」を、数で確かめる
    - 思った結果と違ったら、ログで原因まで追う（`ValueError`はやり直しが尽きた印）
    - 同じ文書への同時の書き込みは、トランザクションのやり直しを増やす。先に読んで減らす
    - 壊して、気づいて、戻すまでの時間を測る
    - cloneは新しいデータベースを作る。できるまで時間がかかる。確かめたら消す

## 片付け

レッスン04で、全部を消して残っていないことを確かめます。続けて進めるなら、そのまま残します。

!!! next "次のレッスン"

    次は、納品です。要件ごとに証拠をそろえ、引き継ぎの資料を作り、全部を消して何も残っていないことをプログラムで確かめます。
