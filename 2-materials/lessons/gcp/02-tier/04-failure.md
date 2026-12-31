---
id: CG01-TIER-004
title: 障害試験と復旧：固めて、切り替えて、戻す
level: クラウド
area: 3層のWebシステム
required: true
time_min: 180
cost: 03の環境で約20円／時間。時間を指定した複製（高可用性の構成のまま）が、置いておくあいだ同じくらいふえる
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "About high availability（Cloud SQL for PostgreSQL）"
    url: "https://cloud.google.com/sql/docs/postgres/high-availability"
  - title: "Use point-in-time recovery（Cloud SQL for PostgreSQL）"
    url: "https://cloud.google.com/sql/docs/postgres/backup-recovery/pitr"
  - title: "Clone instances（Cloud SQL for PostgreSQL）"
    url: "https://cloud.google.com/sql/docs/postgres/clone-instance"
  - title: "Set up an application health check and autohealing（Compute Engine）"
    url: "https://cloud.google.com/compute/docs/instance-groups/autohealing-instances-in-migs"
  - title: "Automatically apply VM configuration updates in a MIG"
    url: "https://cloud.google.com/compute/docs/instance-groups/rolling-out-updates-to-managed-instance-groups"
  - title: "Use IAP for TCP forwarding"
    url: "https://cloud.google.com/iap/docs/using-tcp-forwarding"
---

# 障害試験と復旧：固めて、切り替えて、戻す

## このページでできるようになること

- アプリを固める・データベースを切り替える・全台を入れ替える、を本物で試し、止まった時間を測れる
- 時間を指定してデータベースを複製し（ポイントインタイムリカバリ）、RPOを満たすかを確かめられる
- 測る側の不調を、根拠を付けて結果から分けられる
- 試験の結果と見つけた問題を、お客さま向けの報告にまとめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/02-tier/03-terraform/infra/` | 03で作った環境（動いている状態で始める） |
| `gcp/02-tier/04-failure/probe.py` | 自分で作る（`CG01-TIER-004-H1`） |
| `gcp/02-tier/04-failure/report.yml` | 自分で作る（`CG01-TIER-004-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 03の環境で、1時間に約20円。時間を指定した複製は、元と同じ高可用性の構成で作られる。確かめたらすぐ消す |
| かかる時間 | 試験4つで約1時間半（複製に約21分、全台の入れ替えに約9分、作り直しに約10分） |
| 必要な権限 | 練習用プロジェクトの編集者。IAPを通したSSHを使う |
| 作るもの | 時間を指定した複製のインスタンス1つ（確かめたら消す） |
| 気をつけること | **本番では、お客さまの合意と、決めた時間の中でだけ行う**。今回は練習の環境なので、いつでもよい |

!!! mydiagram "今回作るアーキテクチャ"

    02章の最初のレッスンで描いた自分の構成図（`gcp/02-tier/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の部品を1つずつ止めて、図のとおりに切り替わるかを確かめます
    - 止める前に、「この部品が止まったら、矢印はどう変わるか」を図に書きこんで予想しよう

## 案件の場面

!!! case "引き渡しの前に"

    **お客さま 森さん：** 「ゾーンが止まっても大丈夫」と言われても、本当かどうか分からないんです。
    **先輩 真壁さん：** では、わざと壊してみせましょう。03では、VMを消すのとデータベースの切り替えを試しました。今回は、もっと気づきにくい壊れ方も試します。止まった時間を秒で測って、報告書にします。

## まずイメージをつかもう

!!! analogy "例えると"

    障害試験は、**避難訓練**です。

    - 本当の火事（障害）の前に、非常口（予備のVM、予備のデータベース）が本当に使えるかを試す
    - 何分で全員が出られたか（止まった時間）を測る
    - 訓練で見つかった問題を、報告して直す

    **例えが合わないところ：** 避難訓練は、建物を本当に燃やしません。障害試験は、本物のサーバーを本当に止めます。だから、本番では時間と範囲を決めて行います。

```mermaid
flowchart LR
  P["probe.py<br>0.5秒ごとに /health"] --> LB["ロードバランサー"]
  subgraph T["試験"]
    T1["1. アプリを固める"]
    T2["2. Cloud SQLを<br>切り替える"]
    T3["3. 時間を指定して複製"]
    T4["4. 全台を入れ替え"]
  end
  T --> R["report.yml<br>止まった秒数・RPO・見つけた問題"]
  P --> R
```

## 仕組みを知ろう

### 1. 止まった時間を、外から測る

Cloud SQLの操作の記録は、Googleの中から見た時間です。利用者から見て何秒止まったかは、**外から呼び続けて**測ります。`probe.py`で、0.5秒ごとに`/health`を呼び、失敗が続いた区間を数えます。

外から測ると、**測る側の不調**も混ざります。失敗を見つけたら、ロードバランサーのログと見比べます。

### 2. 「VMが消える」と「アプリが固まる」は違う

03では、VMを消しました。VMが消えれば、どのヘルスチェックもすぐ失敗します。アプリが固まったときは、VMは動いたままです。03で作った2つのヘルスチェックは、次のように働くはずです。

| ヘルスチェック | 確かめること | 固まったときに期待すること |
|---|---|---|
| ロードバランサー用（深い） | HTTPで`/health`。データベースまで | 返事がないので、振り分けをやめる |
| 自動修復用（浅い） | TCPで8080番につながるか | ？（試して確かめる） |

### 3. ポイントインタイムリカバリは「複製」

Cloud SQLで時間を指定して戻すと、**別のインスタンスが新しく作られます**（クローン）。元のインスタンスは上書きされません。複製は、元の設定（高可用性の構成など）を引き継ぎます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>フェイルオーバー（Failover） | 主のシステムが止まったときに、予備に切り替えること |
| <span class="term-star">★</span>ポイントインタイムリカバリ（PITR） | 過去の、指定した時刻の状態にデータを戻すこと |
| ☆自動修復（Autohealing） | MIGが、ヘルスチェックに落ちたVMを作り直す仕組み |
| ☆ローリング更新（Rolling update） | VMを少しずつ入れ替えて、止めずに更新するやり方 |

!!! question "考えてみよう　`CG01-TIER-004-Q1`"

    アプリのプロセスが固まりました。VMは動いていて、OSは8080番の接続を受け付けます。アプリは返事をしません。

    - 自動修復が「TCPで8080番につながるか」だけを見ていると、どうなる可能性がありますか。
    - 自動修復用に、データベースを見ない「浅いHTTPのチェック」を作るとよい理由を説明してください。03で、深いチェックで自動修復して起きたことも思い出してください。

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`probe.py`に、Webサイトを一定の間隔で呼び続け、障害の試験のあいだに止まっていた時間を測るプログラムを書きます。

- `check`：1回呼んで、状態コードとかかった秒数を返す（つながらなければ0）
- `outages`・`summarize`：失敗が続いた区間を探し、成功の割合や、いちばん長く止まった秒数をまとめる
- `main`：URLと間隔をコマンドの引数で受け取り、Ctrl+Cまで呼び続けてCSVに書く

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | コマンドの引数を受け取る：argparse | `main`で、URL・`--interval`・`--summarize`を受け取る |
| 2 | 通信の失敗を、種類で分ける：urllib.error | `check`で、HTTPのエラーは状態コード、つながらないときは0にする |

書く前に、新しく使う2つの書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. コマンドの引数を受け取る：argparse

**目的：** `probe.py`は、`python probe.py URL --interval 0.2`のように、呼ぶURLと間隔を、起動するときに受け取ります。`--summarize ファイル`なら、まとめだけを表示します。こうした引数を読む方法を試します。

`argparse`は、`python probe.py URL --interval 0.2`のような、コマンドの引数を読むための標準ライブラリです。`ArgumentParser()`を作り、`add_argument`で受け取る引数を1つずつ決め、`parse_args()`で読みます。

| `add_argument`の書き方 | 意味 |
|---|---|
| `add_argument("url", nargs="?")` | `--`の付かない引数。`nargs="?"`は「なくてもよい」（なければ`None`） |
| `add_argument("--interval", type=float, default=0.5)` | `--interval 値`の形。`type`で数にする。書かなければ`default`の値 |
| `add_argument("--summarize")` | 書かなければ`None` |

ふつうはコマンドの引数を読みますが、試すときは、`parse_args`にリストを渡せます。

```python title="一般形"
引数の解析 = argparse.ArgumentParser()
引数の解析.add_argument("名前", nargs="?")                    # 位置で渡す引数（? は、なくてもよい）
引数の解析.add_argument("--名前", type=型, default=ない時の値)  # -- で始まる、名前つきの引数
結果 = 引数の解析.parse_args(文字列のリスト)                    # 引数を読む（ふつうは、リストを渡さない）
```

```pycon
>>> import argparse
>>> p = argparse.ArgumentParser()
>>> p.add_argument("url", nargs="?")
_StoreAction(option_strings=[], dest='url', nargs='?', const=None, default=None, type=None, choices=None, required=False, help=None, metavar=None, deprecated=False)
>>> p.add_argument("--interval", type=float, default=0.5)
_StoreAction(option_strings=['--interval'], dest='interval', nargs=None, const=None, default=0.5, type=<class 'float'>, choices=None, required=False, help=None, metavar=None, deprecated=False)
>>> p.add_argument("--summarize")
_StoreAction(option_strings=['--summarize'], dest='summarize', nargs=None, const=None, default=None, type=None, choices=None, required=False, help=None, metavar=None, deprecated=False)
>>> a = p.parse_args(["http://example.com", "--interval", "0.2"])
>>> a.url
'http://example.com'
>>> a.interval
0.2
>>> a.summarize is None
True
>>> a = p.parse_args(["--summarize", "probe.csv"])
>>> a.url is None
True
>>> a.interval
0.5
```

読んだ値は、`a.名前`で取り出します（`--interval`は`a.interval`）。

### 2. 通信の失敗を、種類で分ける：urllib.error

**目的：** 障害の試験では、「サーバーが500を返した」のか「そもそもつながらない」のかを分けて記録したいものです。`check`は、失敗の種類を見分けて、状態コードか0を返します。

`urllib.request.urlopen`（中級で使いました）が失敗すると、`urllib.error`のエラーが起きます。

| エラー | いつ起きるか |
|---|---|
| `urllib.error.HTTPError` | サーバーには届いたが、4xx・5xxが返った。`e.code`に状態コード |
| `urllib.error.URLError` | サーバーに届かなかった（つながらない、名前が引けないなど） |
| `TimeoutError` | `timeout=`の秒数までに返事がなかった |

`HTTPError`は`URLError`の仲間なので、`except`では、`HTTPError`を先に書きます。だれも待っていないポートにつなぐと、`URLError`になります。

```python title="一般形"
issubclass(クラス, 親のクラス)   # クラスが、親のクラスの仲間（子孫）なら True
```

```pycon
>>> import urllib.error
>>> import urllib.request
>>> issubclass(urllib.error.HTTPError, urllib.error.URLError)
True
>>> try:
...     urllib.request.urlopen("http://127.0.0.1:9/", timeout=2)
... except urllib.error.HTTPError as e:
...     print("HTTPError", e.code)
... except urllib.error.URLError as e:
...     print("URLError")
...
URLError
```

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CG01-TIER-004-H1`

**作るファイル：** `gcp/02-tier/04-failure/probe.py`

<!-- design:gcp/02-tier/04-failure/probe.py -->
**`probe.py`の設計**

1. `check(url, timeout=2.0)`：1回呼んで`(状態コード, 秒)`を返す。HTTPのエラーはその状態コード、つながらなければ0。
2. `is_ok(status)`：200以上400未満なら成功。
3. `outages(samples)`：`(時刻, 状態コード)`の並びから、失敗が続いた区間を`(始まり, 次に成功した時刻, 回数)`で返す。最後まで失敗なら、最後の失敗の時刻を終わりにする。
4. `summarize(samples)`：`total`・`failed`・`success_rate`（%）・`outages`・`longest_outage_sec`の辞書。
5. `load(path)`：CSV（`t,status,latency_ms`）を読み直す。
6. `main`：URLを受け取ったら、Ctrl+Cまで呼び続けてCSVに書き、まとめを表示する。`--summarize ファイル`なら、まとめだけを表示する。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-TIER-004-H1
```

## 試してみよう

別のターミナルで`probe.py`を動かしたまま、試験を1つずつ行います。1つ終わるごとにCtrl+Cで止めて、まとめを控えます。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/02-tier/04-failure
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/02-tier/04-failure
URL=$(terraform -chdir=../03-terraform/infra output -raw url)
python probe.py $URL/health --out t1.csv
```

### 試験1：アプリを固める

VMには外部IPアドレスがないので、IAPを通してSSHします。`SIGSTOP`で、プロセスを止めたまま残します（終了しないので、systemdも起動し直しません）。

```bash
gcloud compute instances list --filter="name~uitho-maruyama-app" --format="value(name,zone.basename())"
gcloud compute ssh <VMの名前> --zone <ゾーン> --tunnel-through-iap \
  --command "sudo systemctl kill -s SIGSTOP shop"
```

ようすは、次の2つで見ます。

```bash
gcloud compute backend-services get-health uitho-maruyama-app --global \
  --format="value(status.healthStatus[].healthState)"
gcloud compute instance-groups managed list-instances uitho-maruyama-app --region asia-northeast1 \
  --format="value(name,currentAction,instanceHealth[0].detailedHealthState)"
```

実際の結果です（固めた時刻を0秒とします）。

| 時間 | 起きたこと |
|---|---|
| 0〜35秒 | 11回の失敗が、とびとびに起きた。どれもタイムアウト。ロードバランサーのログは504（`backend_timeout`）と503（`failed_to_connect_to_backend`） |
| 約40秒 | ロードバランサーのヘルスチェックが、固めたVMを`UNHEALTHY`にした。このあとの失敗はない |
| 87秒 | 自動修復のチェックが`TIMEOUT`になり、MIGが作り直しを決めた（`recreateInstance`） |
| 約8分 | VMの停止が始まった。決めてから約6分半あとだった |
| 625秒 | 作り直したVMが`HEALTHY`になった |

自動修復のTCPのチェックが失敗したのは、アプリの待ち行列（`ss -ltn`で見ると5）が、あふれたからと考えられます。固まったプロセスは接続を受け取らないので、OSの待ち行列がいっぱいになると、新しい接続を受け付けなくなります。待ち行列の大きいアプリなら、TCPはつながり続けたかもしれません。

!!! warning "測る側の不調も、混ざる"

    この試験の途中（固めてから約9分後）、58秒のあいだに48回の失敗が続きました。調べると、測る側の問題でした。

    - 失敗の多くが、1〜2ミリ秒で返っていた。ふだんの往復は約65ミリ秒なので、ロードバランサーまで届いていない
    - 同じ時間のロードバランサーのログは、すべて200だった
    報告では、この区間を根拠と一緒に`excluded`に分けます。黙って消すのも、そのまま「58秒止まった」と書くのも、まちがいです。

### 試験2：データベースを切り替える

```bash
DB=$(terraform -chdir=../03-terraform/infra output -raw db_instance)
gcloud sql instances describe $DB --format="value(gceZone,secondaryGceZone)"
gcloud sql instances failover $DB
```

コマンドは36秒で終わり、主のゾーンは`asia-northeast1-c`から`asia-northeast1-b`に変わりました。利用者から見ると、約32秒のあいだに16回の失敗がありました（タイムアウトのあと503）。03では16.6秒でした。切り替えの時間は、毎回ばらつきます。

### 試験3：時間を指定して複製する

注文を3件入れ、時刻を控え、もう1件入れます。

```bash title="一般形"
date -u +形          # 今の時刻（-u は UTC）を、形のとおりに表示する（%Y は年、%m は月、…）
```

```bash
for i in 1 2 3; do
  curl -s -X POST $URL/api/orders -H 'Content-Type: application/json' -d "{\"item\":\"控えの前$i\",\"qty\":1}"
done
MARK=$(date -u +%Y-%m-%dT%H:%M:%SZ); sleep 2
curl -s -X POST $URL/api/orders -H 'Content-Type: application/json' -d '{"item":"控えの後","qty":1}'
gcloud sql instances clone $DB uitho-maruyama-pitr --point-in-time=$MARK
```

実際には、控えてから11秒後に複製を頼み、受け付けられました。複製が使えるようになるまで、約21分かかりました。gcloudは10分で待つのをやめて「時間がかかっている」と表示しますが、作業は続いています。`gcloud sql instances describe uitho-maruyama-pitr --format="value(state)"`が`RUNNABLE`になるまで待ちます。

複製は、元と同じ`REGIONAL`（高可用性の構成）で作られていました。中身は、VMにSSHし、複製のプライベートIPアドレスへ接続して確かめました。

| インスタンス | 注文 |
|---|---|
| 複製 | id 1〜3（控えの前の3件） |
| 本番 | id 1〜4（控えの後の1件もある） |

**確かめたら、すぐに消します。**

```bash
gcloud sql instances delete uitho-maruyama-pitr --quiet
```

!!! warning "使えるようになっても、複製の作業はまだ終わっていなかった"

    実際には、すぐに消そうとして失敗しました。

    - 複製を消すと、409（ほかの操作が進行中）になった
    - 03の`terraform destroy`も、元のインスタンスで止まった（複製の作業中は消せない）

    `gcloud sql operations list --instance=uitho-maruyama-pitr`で見ると、`CLONE`の操作が続いていました。使えるようになってから約16分後、始めてから約36分後に終わりました。そのあいだ、元のインスタンスと複製の両方の費用がかかります。

    ```bash
    gcloud sql operations list --instance=uitho-maruyama-pitr --filter="status!=DONE" \
      --format="value(operationType,status)"   # 何も出なくなってから消す
    ```

### 試験4：全台を入れ替える

```bash
gcloud compute instance-groups managed rolling-action replace uitho-maruyama-app \
  --region asia-northeast1 --max-surge=3 --max-unavailable=0
```

新しいVMを先に作り、確かめてから古いVMを消しました。512秒で入れ替わり、そのあいだの1,089回はすべて200でした。

## 自分で書いてみよう　`CG01-TIER-004-H2`

**作るファイル：** `gcp/02-tier/04-failure/report.yml`

<!-- design:gcp/02-tier/04-failure/report.yml -->
**`report.yml`の設計**

1. `targets`：`availability_pct`（99.9）・`rpo_min`（5）・`outage_budget_sec`（1回の障害で許す秒数。チームで決める）。
2. `tests`：4つの試験（`app_hang`・`db_failover`・`point_in_time_restore`・`rolling_update`）。
    - それぞれに`action`・`expected`・`observed`（測った数字）・`meets_target`
    - `app_hang`の`observed`には、`outage_sec`と`repair_started_sec`
    - `point_in_time_restore`の`observed`には、`restorable_lag_sec`と`orders_match`
    - ほかの2つの`observed`には、`outage_sec`
3. `excluded`：測る側の不調として除いた区間。`when`・`reason`・`evidence`。
4. `findings`：試験で見つけた問題を2つ以上。`issue`・`risk`・`action`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-TIER-004-H2
```

!!! question "考えてみよう　`CG01-TIER-004-Q2`"

    今回の試験では、ゾーン全体が止まる場面は試していません（1台のアプリと、データベースの切り替えだけ）。

    - 時間を指定した複製に約21分かかりました。お客さまに「データをまちがえて消しても、すぐ戻せます」と言ってよいですか。RTO（復旧までの時間）の考え方で答えてください。
    - ゾーンが止まったとき、今回の構成で心配なところはどこですか（VMの台数と、自動修復の遅れから考えてください）。

## Claudeと答え合わせしよう

```text
CG01-TIER-004-H2
report.yml を、まるやまスーパーの森さんに渡す報告として読んで、分かりにくいところや足りない試験を指摘してください。
```

!!! essential "ここが大事"

    - 「止まらない構成」は、わざと壊して、外から測って、はじめて言える
    - VMが消えるのと、アプリが固まるのは違う。どのヘルスチェックが気づくかを、試して確かめる
    - 時間を指定して戻すと、別のインスタンスができる。かかる時間（RTO）まで測る
    - 測る側の不調は、根拠を付けて分ける。黙って消さない

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `gcloud compute ssh`がつながらない | `--tunnel-through-iap`を付けたか。ファイアウォールが`35.235.240.0/20`から22番を許しているか |
| `clone`が10分で「時間がかかっている」と止まる | 作業は続いている。`state`が`RUNNABLE`になるまで待つ |
| `failover`で409が返る | 前の切り替えの直後。数分待つ |
| 複製を消すと409、`destroy`が止まる | 複製の`CLONE`の操作が、まだ続いていないか（`gcloud sql operations list`） |
| 固めたVMが、いつまでも作り直されない | 自動修復の`initial_delay_sec`（300秒）の中ではないか。作り直しを決めてから、始まるまでにも数分かかる |

## 片付け

ここで、02章で作ったものをすべて消します。

```bash
gcloud sql instances list --filter="name~uitho-maruyama" --format="value(name)"
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/02-tier/03-terraform/infra
terraform destroy -var="project_id=自分のプロジェクトID"
```

最初の行で、複製（`uitho-maruyama-pitr`）が残っていないことを確かめてから、`destroy`します。複製の操作が続いているあいだは、元のインスタンスも消せません。

!!! next "次のレベル"

    次の章では、コンテナにします。アプリをコンテナに入れ、サーバーを持たないCloud Runで動かします。
