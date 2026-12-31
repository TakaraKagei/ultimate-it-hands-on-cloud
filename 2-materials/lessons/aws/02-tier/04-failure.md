---
id: CA01-TIER-004
title: 障害試験と復旧：止めて、切り替えて、戻す
level: クラウド
area: 3層のWebシステム
required: true
time_min: 180
cost: 03の環境で約40円／時間。時間を指定して戻したデータベース（シングルAZ）が、置いておくあいだ約4円／時間ふえる
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Failing over a Multi-AZ DB instance（Amazon RDS）"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZ.Failover.html"
  - title: "Rebooting a DB instance（--force-failover）"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_RebootInstance.html"
  - title: "Restoring a DB instance to a specified time（Amazon RDS）"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html"
  - title: "Use an instance refresh to update instances in an Auto Scaling group"
    url: "https://docs.aws.amazon.com/autoscaling/ec2/userguide/asg-instance-refresh.html"
  - title: "Health checks for Application Load Balancer target groups"
    url: "https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html"
  - title: "AWS Fault Injection Service"
    url: "https://docs.aws.amazon.com/fis/latest/userguide/what-is.html"
---

# 障害試験と復旧：止めて、切り替えて、戻す

## このページでできるようになること

- サーバーを止める・データベースを切り替える・全台を入れ替える、を本物で試し、止まった時間を測れる
- 時間を指定してデータベースを戻し（ポイントインタイムリカバリ）、RPOを満たすかを確かめられる
- 試験の結果と見つけた問題を、お客さま向けの報告にまとめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/02-tier/03-terraform/infra/` | 03で作った環境（動いている状態で始める） |
| `aws/02-tier/04-failure/probe.py` | 自分で作る（`CA01-TIER-004-H1`） |
| `aws/02-tier/04-failure/report.yml` | 自分で作る（`CA01-TIER-004-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 03の環境で、1時間に約40円。時間を指定して戻したデータベースは、db.t4g.microのシングルAZで1時間0.025ドル。確かめたらすぐ消す |
| かかる時間 | 試験4つで約2時間（戻すのに約10分、全台の入れ替えに約9分） |
| 必要な権限 | 00章の練習用の権限 |
| 作るもの | 時間を指定して戻したデータベース1つ（確かめたら消す） |
| 気をつけること | **本番では、お客さまの合意と、決めた時間の中でだけ行う**。今回は練習の環境なので、いつでもよい |

!!! mydiagram "今回作るアーキテクチャ"

    02章の最初のレッスンで描いた自分の構成図（`aws/02-tier/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の部品を1つずつ止めて、図のとおりに切り替わるかを確かめます
    - 止める前に、「この部品が止まったら、矢印はどう変わるか」を図に書きこんで予想しよう

## 案件の場面

!!! case "引き渡しの前に"

    **お客さま 森さん：** 「ゾーンが止まっても大丈夫」と言われても、本当かどうか分からないんです。
    **先輩 真壁さん：** では、わざと壊してみせましょう。サーバーを止め、データベースを切り替え、時間を指定して戻します。止まった時間を秒で測って、報告書にします。

## まずイメージをつかもう

!!! analogy "例えると"

    障害試験は、**避難訓練**です。

    - 本当の火事（障害）の前に、非常口（予備のサーバー、予備のデータベース）が本当に使えるかを試す
    - 何分で全員が出られたか（止まった時間）を測る
    - 訓練で見つかった問題（非常口の前に荷物がある）を、報告して直す

    **例えが合わないところ：** 避難訓練は、建物を本当に燃やしません。障害試験は、本物のサーバーを本当に止めます。だから、本番では時間と範囲を決めて行います。

```mermaid
flowchart LR
  P["probe.py<br>0.5秒ごとに /health"] --> ALB["ALB"]
  subgraph T["試験"]
    T1["1. サーバーを1台終了"]
    T2["2. データベースを<br>強制フェイルオーバー"]
    T3["3. 時間を指定して戻す"]
    T4["4. 全台を入れ替え"]
  end
  T --> R["report.yml<br>止まった秒数・RPO・見つけた問題"]
  P --> R
```

## 仕組みを知ろう

### 1. 止まった時間を、外から測る

AWSのイベントの記録（「フェイルオーバーが始まった・終わった」）は、AWSの中から見た時間です。利用者から見て何秒止まったかは、**外から呼び続けて**測ります。`probe.py`で、0.5秒ごとに`/health`を呼び、失敗が続いた区間を数えます。

### 2. Multi-AZのフェイルオーバー

`aws rds reboot-db-instance --force-failover`で、予備のデータベースに切り替えます。RDSは、データベースの名前（DNS）の向き先を、予備のほうへ変えます。アプリは、名前で接続し直せば新しい主につながります。

### 3. ポイントインタイムリカバリ

RDSは、取引の記録（トランザクションログ）を5分ごとに送ります。`LatestRestorableTime`（戻せるいちばん新しい時刻）より前なら、秒の単位で時刻を指定できます。戻すと**別のデータベースが新しく作られます**。元のデータベースは上書きされません。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>フェイルオーバー（Failover） | 主のシステムが止まったときに、予備に切り替えること |
| <span class="term-star">★</span>ポイントインタイムリカバリ（PITR） | 過去の、指定した時刻の状態にデータを戻すこと |
| ☆カオスエンジニアリング | 本番に近い環境で、わざと障害を起こして、弱いところを先に見つけるやり方。AWSにはFault Injection Serviceがある |

!!! question "考えてみよう　`CA01-TIER-004-Q1`"

    RDSが作ったデータベースのパスワードは、既定で7日ごとに自動で変わります。03の`user_data`は、サーバーの起動のときに1回だけ、Secrets Managerからパスワードを読んでいます。

    - パスワードが変わったあと、何が起きますか。すぐ起きることと、時間がたってから起きることに分けてください（アプリはリクエストごとに接続し直していることに注意してください）。
    - この問題を防ぐ方法を2つ挙げてください。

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

## 自分で書いてみよう　`CA01-TIER-004-H1`

**作るファイル：** `aws/02-tier/04-failure/probe.py`

<!-- design:aws/02-tier/04-failure/probe.py -->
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
python check.py CA01-TIER-004-H1
```

## 試してみよう

別のターミナルで`probe.py`を動かしたまま、試験を1つずつ行います。1つ終わるごとにCtrl+Cで止めて、まとめを控えます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/02-tier/04-failure
URL=$(terraform -chdir=../03-terraform/infra output -raw url)
python probe.py $URL/health --out t1.csv
```

### 試験1：サーバーを1台止める

```bash
ID=$(aws ec2 describe-instances --filters Name=tag:lesson,Values=02-tier Name=instance-state-name,Values=running \
  Name=availability-zone,Values=ap-northeast-1a --query 'Reservations[0].Instances[0].InstanceId' --output text)
aws ec2 terminate-instances --instance-ids $ID
```

実際の結果です。止めたサーバーに振り分けられていたリクエストが、約12秒のあいだ失敗しました（502が7回、タイムアウトが2回）。失敗はとびとびで、もう一方のゾーンのサーバーに振り分けられたリクエストは成功していました。Auto Scalingが新しいサーバーを足し、約83秒後から振り分けられるようになりました。

ALBのヘルスチェック（10秒ごと、2回失敗で外す）が、止まったサーバーを見つけるまでのあいだ、一部のリクエストが失敗します。

### 試験2：データベースを切り替える

```bash
aws rds reboot-db-instance --db-instance-identifier uitho-maruyama --force-failover
aws rds describe-events --source-type db-instance --source-identifier uitho-maruyama --duration 30 \
  --query 'Events[].[Date,Message]' --output text
```

```text
2026-12-22T09:47:26Z  Multi-AZ instance failover started.
2026-12-22T09:47:50Z  Multi-AZ instance failover completed.
```

利用者から見ると、503が11回、約11秒続きました。主のゾーンは、ap-northeast-1cからap-northeast-1aに変わりました。

### 試験3：時間を指定して戻す

注文を入れ、その時刻を控えます。`LatestRestorableTime`が控えた時刻を過ぎるまで待ってから戻します。

```bash title="一般形"
date -u +形          # 今の時刻（-u は UTC）を、形のとおりに表示する（%Y は年、%m は月、…）
```

```bash
MARK=$(date -u +%Y-%m-%dT%H:%M:%SZ)
curl -s -X POST $URL/api/orders -H 'Content-Type: application/json' -d '{"item":"控えの注文","qty":1}'
aws rds describe-db-instances --db-instance-identifier uitho-maruyama \
  --query 'DBInstances[0].LatestRestorableTime' --output text   # MARK を過ぎるまで待つ
aws rds restore-db-instance-to-point-in-time \
  --source-db-instance-identifier uitho-maruyama --target-db-instance-identifier uitho-maruyama-pitr \
  --restore-time $MARK --db-instance-class db.t4g.micro --no-multi-az --no-publicly-accessible \
  --db-subnet-group-name uitho-maruyama --vpc-security-group-ids <データベースのグループのID> \
  --tags Key=project,Value=uitho-cloud Key=lesson,Value=02-tier
aws rds wait db-instance-available --db-instance-identifier uitho-maruyama-pitr
```

実際には、控えた時刻を`LatestRestorableTime`が過ぎるまで約2分45秒、戻すのに606秒かかりました。戻したデータベースの注文は、本番と同じ4件（いちばん大きいidは5）でした。中身は、Run Commandでサーバーから戻したデータベースに接続して確かめました。

**確かめたら、すぐに消します。**

```bash
aws rds delete-db-instance --db-instance-identifier uitho-maruyama-pitr --skip-final-snapshot --delete-automated-backups
```

### 試験4：全台を入れ替える

```bash title="一般形"
aws autoscaling start-instance-refresh --auto-scaling-group-name グループ名 [オプション]   # 全台を順に入れ替える
```

```bash
aws autoscaling start-instance-refresh --auto-scaling-group-name uitho-maruyama-app \
  --preferences MinHealthyPercentage=50,InstanceWarmup=120
```

553秒で全台が入れ替わり、そのあいだの894回はすべて200でした。

## 自分で書いてみよう　`CA01-TIER-004-H2`

**作るファイル：** `aws/02-tier/04-failure/report.yml`

<!-- design:aws/02-tier/04-failure/report.yml -->
**`report.yml`の設計**

1. `targets`：`availability_pct`（99.9）・`rpo_min`（5）・`outage_budget_sec`（1回の障害で許す秒数。チームで決める）。
2. `tests`：4つの試験（`instance_termination`・`db_failover`・`point_in_time_restore`・`rolling_update`）。
    - それぞれに`action`・`expected`・`observed`（測った数字）・`meets_target`
    - `point_in_time_restore`の`observed`には、`restorable_lag_sec`と`orders_match`
    - ほかの3つの`observed`には、`outage_sec`
3. `findings`：試験で見つけた問題を2つ以上。`issue`・`risk`・`action`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-TIER-004-H2
```

!!! question "考えてみよう　`CA01-TIER-004-Q2`"

    今回の試験では、ゾーン全体が止まる場面は試していません（1台のサーバーと、データベースの切り替えだけ）。

    - ゾーン全体の停止に近い状況を、練習の環境で作るには、どうすればよいですか（AWSの機能やサービスを挙げてください）。
    - ゾーンが止まったとき、今回の構成で心配なところはどこですか。

## Claudeと答え合わせしよう

```text
CA01-TIER-004-H2
report.yml を、まるやまスーパーの森さんに渡す報告として読んで、分かりにくいところや足りない試験を指摘してください。
```

!!! essential "ここが大事"

    - 「止まらない構成」は、わざと壊して、外から測って、はじめて言える
    - 時間を指定して戻すと、別のデータベースができる。戻したあとの切り替えの手順まで決めておく
    - 試験で見つかった問題（パスワードのローテーション、接続の数、深いヘルスチェック）を、報告に書いて直す

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `restore-time`を指定すると、エラーになる | `LatestRestorableTime`より後の時刻を指定していないか。約5分待つ |
| 戻したデータベースにつながらない | 元と同じサブネットグループとセキュリティグループを指定したか |
| `probe.py`がずっと0を返す | URLの末尾の`/health`。ALBのセキュリティグループが、自分の場所から80番を許しているか |

## 片付け

ここで、02章で作ったものをすべて消します。

```bash
aws rds describe-db-instances --query 'DBInstances[?starts_with(DBInstanceIdentifier,`uitho-maruyama`)].DBInstanceIdentifier'
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/02-tier/03-terraform/infra
terraform destroy
```

1つ目のコマンドで、`uitho-maruyama-pitr`が残っていないかを確かめます。残っていたら、上の`delete-db-instance`で消します。そのあとで、03の「片付け」のコマンドで、データベース・NAT・サーバーが残っていないかを確かめます。

!!! next "次のレベル"

    03章では、サーバーの代わりにコンテナで同じようなシステムを動かします。ECS（Fargate）を使い、イメージの作り方と配り方の妥当性を考えます。
