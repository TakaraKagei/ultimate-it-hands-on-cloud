---
id: CA01-K8S-003
title: 運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す
level: クラウド
area: Kubernetes
required: true
time_min: 150
cost: 約55円（02のクラスタを1時間ほど使い続ける）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Horizontal Pod Autoscaling（Kubernetes）"
    url: "https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/"
  - title: "Deployments：Rolling Update（Kubernetes）"
    url: "https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment"
  - title: "Resource Quotas（Kubernetes）"
    url: "https://kubernetes.io/docs/concepts/policy/resource-quotas/"
  - title: "Send control plane logs to CloudWatch Logs（EKS）"
    url: "https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html"
---

# 運用する：負荷で台数を増やし、止めずに入れ替え、壊れた版から戻す

## このページでできるようになること

- 負荷をかけて、HPAがプランの最大台数まで増やし、負荷が止まると戻すことを確かめられる
- 負荷をかけたまま入れ替えて、失敗が出ないことを確かめられる
- 壊れた版に入れ替えたときの様子を読み、前の版に戻せる
- 上限（ResourceQuota）に当たったときのメッセージを読み、原因を説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| 02のクラスタと、`02-eks/out/` | 02で作ったもの |
| `aws/10-k8s/03-ops/load.py` | 自分で作る（`CA01-K8S-003-H1`） |
| `aws/10-k8s/03-ops/results.yml` | 自分で作る（`CA01-K8S-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約55円。02のクラスタを1時間ほど使う。負荷をかけている間は、Podが最大6つになる |
| かかる時間 | 書くのに約1時間、試すのに約1時間 |
| 前提 | 02のクラスタ・テナントのAPI・ALBが動いている。`A`にALBのアドレスを入れておく |

!!! mydiagram "今回作るアーキテクチャ"

    10章の最初のレッスンで描いた自分の構成図（`aws/10-k8s/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の API の台数が、負荷で増えたり減ったりします。止めずに入れ替え、壊れた版から戻します
    - 図の API に、台数の上限と、入れ替えのときに何台ずつ替えるかを書きこもう

## 案件の場面

!!! case "朝5時の一斉配信"

    **開発リーダー 鳴海さん：** かもめ物流が朝5時にシフトを配ると、今は全部が遅くなります。新しい仕組みで同じことが起きないか、試せますか。
    **先輩 真壁さん：** 両方のテナントに同時に負荷をかけよう。premiumのかもめ物流は4台まで、standardのひまわり保育園は2台まで増えるはず。そのまま入れ替えもして、失敗が出ないかも見よう。
    **CTO 早瀬さん：** 更新に失敗したときに、どう戻すかも決めておいてください。

## まずイメージをつかもう

!!! analogy "例えると"

    HPAとローリング更新は、**混み具合でレジを開けるスーパーと、レジ係の交代**です。

    - 列が長くなると（CPUが60%を超えると）、レジを開ける。ただし、店ごとに開けてよい数が決まっている（プランの最大台数）
    - 空いても、すぐには閉めない（5分は様子を見る）
    - 交代は、新しい係がレジに立ってから、前の係が抜ける（`maxUnavailable: 0`）。新しい係が準備できなければ、前の係が続ける

    **例えが合わないところ：** 本物のレジ係はすぐ立てますが、Podは置く場所がないと、ノードが足されるまで待つことがあります。

```mermaid
flowchart LR
  L["load.py<br>8本ずつ同時に"] --> G["ALB"]
  G --> K["tenant-kamome<br>1 → 3 → 4台"]
  G --> H["tenant-himawari<br>1 → 2台（上限）"]
  HPA["HPA<br>CPU 60%"] -. 台数を決める .-> K
  HPA -. 台数を決める .-> H
```

## 仕組みを知ろう

### 1. HPAの動き

HPAは、Podの`requests`に対するCPUの使い方（%）を見て、台数を決めます。目安の60%を超えると増やし、下回ると減らします。

| 動き | 既定の振る舞い |
|---|---|
| 増やす | すぐに増やす（この教材では、約20秒で3台、約50秒で4台） |
| 減らす | 直近5分の中で、いちばん多かった台数より下げない（急に減らして、また増やすのを防ぐ） |

`requests`がないと、CPUの使い方を%で出せず、HPAは動きません。

### 2. ローリング更新

01で、Deploymentを`maxUnavailable: 0`・`maxSurge: 1`にしました。新しいPodを1つ足し、`/readyz`が200を返してから、古いPodを1つ止めます。これを台数分くり返します。

新しい版のPodが準備できなければ、古いPodは止まりません。入れ替えは途中で止まり、`kubectl rollout status`は時間切れになります。

### 3. 戻す

Deploymentは、前の版の設定を覚えています。`kubectl rollout undo`で、1つ前の版に戻せます。

`rollout undo`は、`kubectl apply`で使ったファイルを書き換えません。戻したあとは、ファイルのほうも直します。直さないと、次の`apply`で壊れた版に戻ります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ローリング更新 | Podを少しずつ新しい版に入れ替えること。止めずに更新できる |
| ☆スケールダウンの安定化 | 台数を減らす前に、しばらく様子を見ること。HPAの既定は5分 |
| ☆ロールバック | 前の版に戻すこと |
| ☆p95 | 待ち時間を短い順に並べたとき、95%のところの値。遅いほうの利用者の体感に近い |

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`load.py`に、EKSで動くAPIに負荷をかけて、Podが自動で増えるか、応答が遅くならないかを測るプログラムを書きます。

- `worker`：決めた時刻まで、リクエストをくり返し送り、時刻・状態コード・かかった時間を記録する
- `summarize`：10秒ごとに、件数・失敗の数・p50・p95をまとめる
- `main`：`worker`を同時にいくつも動かし、結果を表示する

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 同時に何本も送る：threading | `main`で、`worker`をいくつも同時に動かす |
| 2 | 真ん中の値と、95%の値：statistics | `summarize`で、p50とp95を求める |

書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 同時に何本も送る：threading

**目的：** 1本ずつ順に送るだけでは、Podが増えるほどの負荷になりません。`main`は、`worker`を別々の流れで同時に動かします。

負荷をかけるには、リクエストを同時に何本も送ります。`threading.Thread(target=関数, args=(引数, …))`で、関数を別の流れ（**スレッド**）で動かす準備をし、`.start()`で動かし始め、`.join()`で終わるのを待ちます。

いくつものスレッドが、同じリストに書きこむと、ぶつかって壊れることがあります。`threading.Lock()`（鍵）を作り、`with lock:`の中だけで書きこむと、1度に1つのスレッドしか入れません。

```pycon
>>> import threading, time
>>> out, lock = [], threading.Lock()
>>> def worker(name):
...     for i in range(3):
...         time.sleep(0.01)
...         with lock:
...             out.append(name)
...
>>> threads = [threading.Thread(target=worker, args=(f"w{n}",)) for n in range(4)]
>>> for th in threads:
...     th.start()
...
>>> for th in threads:
...     th.join()
...
>>> len(out)
12
>>> sorted(set(out))
['w0', 'w1', 'w2', 'w3']
```

4つのスレッドが3回ずつ書いたので、12件です。`args=(f"w{n}",)`の最後の`,`は、要素が1つのタプルの印です。

### 2. 真ん中の値と、95%の値：statistics

**目的：** 平均だけでは、ほとんどが速くて一部がとても遅いことに気づけません。`summarize`は、真ん中の値と、95%がこれより速いという値を求めます。

応答の時間は、平均より、**p50**（真ん中。半分はこれより速い）と**p95**（95%はこれより速い）で見ます。`statistics.median(リスト)`は真ん中の値です。`statistics.quantiles(リスト, n=20)`は、小さい順に並べたものを20等分する境目（19個）を返します。その19個目（番号は18）が、p95です。

```pycon
>>> import statistics
>>> ms = list(range(1, 101))
>>> statistics.median(ms)
50.5
>>> len(statistics.quantiles(ms, n=20))
19
>>> statistics.quantiles(ms, n=20)[18]
95.95
```

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CA01-K8S-003-H1`

**作るファイル：** `aws/10-k8s/03-ops/load.py`

<!-- design:aws/10-k8s/03-ops/load.py -->
**`load.py`の設計**

1. `worker(url, host, until, out, lock)`：`until`まで、`Host`ヘッダーを付けてくり返し送る。`(送った時刻, 状態コード, ミリ秒)`を`out`に足す。届かない・時間切れは状態コード0。
2. `summarize(out, start, secs, step=10)`：`step`秒ごとに、件数・失敗（200以外）の数・成功した分の`p50`・`p95`（20件以上のとき）を返す。
3. `codes(out)`：状態コードごとの件数。
4. `main`：`IP ホスト名 秒数 [同時に送る数] [work]`。`work`を付けると`/shifts?work=…`に送る（APIが1件ごとにCPUをその時間だけ使う）。10秒ごとの行と、合計を表示する。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-K8S-003-H1
```

## 試してみよう

### 負荷で台数を増やす

別のターミナルで台数を見ながら、2つのテナントに同時に8分間、負荷をかけます。

```bash
kubectl get hpa -A -w
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/10-k8s/03-ops
python load.py $A kamome.shift.example 480 8 200 > kamome.txt &
python load.py $A himawari.shift.example 480 8 200 > himawari.txt
```

この教材で測った結果です。

| テナント | 台数 | 待ち時間（p50） | 失敗 |
|---|---|---|---|
| かもめ物流（premium） | 1 → 3 → 4 | 465ms → 315ms | 0 / 11,643件 |
| ひまわり保育園（standard） | 1 → 2 | 455ms → 400ms（2台で止まる） | 0 / 9,174件 |

かもめ物流は4台まで増えて、待ち時間が下がりました。ひまわり保育園は2台で止まり、待ち時間はかもめ物流より高いままでした。**プランの約束どおりに、テナントごとに分かれて増えています。** 6つのPodは、Auto Modeのノード1台に収まりました。負荷が止まってから1台に戻るまでは、ひまわり保育園で約6分でした。

### 止めずに入れ替える

負荷をかけたまま、かもめ物流（4台）を入れ替えます。ここでは、環境変数を変えて入れ替えを起こします。

```bash title="一般形"
kubectl set env deploy/名前 -n 名前空間 変数=値   # 環境変数を変える（Pod が入れ替わる）
```

```bash
python load.py $A kamome.shift.example 150 8 200 > roll.txt &
sleep 20
kubectl set env deploy/api -n tenant-kamome RELEASE=2027-01-04
kubectl rollout status deploy/api -n tenant-kamome
```

4台の入れ替えに88秒かかり、その間の3,963件はすべて200でした。

### 壊れた版に入れ替えて、戻す

存在しない版のイメージに入れ替えてみます。

```bash
kubectl set image deploy/api -n tenant-kamome api=<リポジトリのURL>:v9
kubectl rollout status deploy/api -n tenant-kamome --timeout=90s
kubectl get pods -n tenant-kamome
```

```text
error: timed out waiting for the condition
api-…   0/1   ImagePullBackOff
api-…   1/1   Running        （古い版が4台）
```

新しいPodはイメージを取れず、準備できません。古い4台は動き続け、外からは200が返り続けました。**利用者には見えませんが、入れ替えは失敗しています。** `rollout status`の時間切れで気づきます。

```bash
kubectl rollout undo deploy/api -n tenant-kamome
```

1秒ほどで、新しいPodは消え、元の版に戻りました。このとき`kubectl`は、「`kubectl apply`で使ったファイルとずれる」という警告を出しました。

### 上限に当たる

ひまわり保育園の名前空間に、`requests`を書かないDeployment（4台）を足してみます。

```bash title="一般形"
kubectl create deployment 名前 -n 名前空間 --image=イメージ --replicas=台数 [-- コマンド]   # Deployment を手で作る
```

```bash
kubectl create deployment hog -n tenant-himawari --image=<リポジトリのURL>:v1 --replicas=4 -- sleep 3600
kubectl get deploy hog -n tenant-himawari
kubectl get events -n tenant-himawari --field-selector reason=FailedCreate
kubectl describe quota -n tenant-himawari
kubectl delete deploy hog -n tenant-himawari
```

```text
hog   2/4   2     2     9s
… exceeded quota: tenant-quota, requested: limits.memory=256Mi,pods=1,requests.cpu=250m,requests.memory=256Mi, used: … requests.cpu=1, … limited: … requests.cpu=1 …
```

4台のうち2台だけが作られ、残りは断られました。01のLimitRangeが、書いていない`requests`に既定の値（CPU 250m・メモリ 256Mi）を付けたので、上限に収まる分までは作られたのです。ResourceQuotaが、ひまわり保育園の使える量を守っています。

ここで気づくことがあります。上限は、**テナントの中で分け合う**ものです。`hog`が上限を使っている間、ひまわり保育園のAPIは、負荷が来ても増えられません。ResourceQuotaは、テナントの外（ほかのテナント）への影響を止めます。テナントの中には、余計なものを置かないようにします。

### ログを見る

```bash title="一般形"
kubectl logs -n 名前空間 deploy/名前 [--since=時間]   # コンテナのログを見る
```

```bash
kubectl logs -n tenant-kamome deploy/api --since=10m | tail -3
```

```text
{"tenant": "kamome", "msg": "\"GET /readyz HTTP/1.1\" 200 -"}
```

APIは、1行のJSONでログを出しています（`app.py`の`log_message`）。負荷のないときのログは、ほとんどがkubeletとALBが確かめに来た`/readyz`・`/healthz`でした。確かめるための道をログに出さなければ、本当の利用の記録が読みやすくなります。

`kubectl logs`で読めるのは、いま動いているPodのログだけです。Podが消えると、ログも読めなくなります。ログを残して検索するには、CloudWatch Logsなどに送る仕組みを足します（11章で扱います）。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-K8S-003-H2
```

<!-- design:aws/10-k8s/03-ops/results.yml -->
**`results.yml`の設計**

1. `autoscaling`：テナントごとの`replicas`（増えた順）・`p50_ms`・`errors`・`requests`と、`scale_down_seconds`。
2. `rolling_update`：`seconds`・`requests`・`errors`。
3. `bad_rollout`：`new_pod`（新しいPodの状態）・`old_pods_serving`・`rollback`。
4. `quota`：`extra_deployment`（`rejected`）・`created_pods`（何台まで作られたか）・`message`・`note`。
5. `logging`：`noise`・`where`（どこで読んだか）・`fix`。
6. `observations`：気づいたこと（2つ以上）。
<!-- /design -->

!!! question "考えてみよう　`CA01-K8S-003-Q1`"

    かもめ物流は毎朝5時に一斉配信します。HPAは、CPUが上がってから台数を増やします。

    - 朝5時の最初の数十秒、待ち時間が長くなるのを防ぐには、どうしますか。
    - その方法で、費用はどう変わりますか。

!!! question "考えてみよう　`CA01-K8S-003-Q2`"

    壊れた版に入れ替えたとき、利用者には何も見えませんでした。

    - 見えないのに、なぜ困るのですか。
    - 入れ替えの失敗に、人が気づく仕組みを考えてください（何を見張り、誰に知らせるか）。

## Claudeと答え合わせしよう

```text
CA01-K8S-003-H2
results.yml を見て、シフトくんの更新と障害対応の手順書に、何を書けばよいか一緒に考えてください。
```

!!! essential "ここが大事"

    - HPAはrequestsに対する%で動く。プランごとの最大台数で、テナントごとに分かれて増える
    - `maxUnavailable: 0`と準備の確かめ（readiness）で、止めずに入れ替える。失敗しても古いPodが動き続けるので、時間切れで気づいて戻す
    - ResourceQuotaは、テナントの外への影響を止める。テナントの中では上限を分け合うので、requestsを書き、余計なものを置かない

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| HPAの`TARGETS`が`<unknown>` | metrics-serverのアドオンがあるか。Podに`requests.cpu`があるか |
| 負荷が止まっても台数が減らない | 既定で5分は減らさない。その間に別の負荷（入れ替えなど）があると、さらに延びる |
| 入れ替え中に502・503が出る | `maxUnavailable`が0か。readinessProbeが、本当に準備できてから200を返すか |
| `rollout undo`のあと、`apply`で壊れた版に戻った | ファイルのイメージの版を直したか |

## 片付け

10章をここで終えるときは、02の`teardown.sh`で、すべて消します。

```bash title="一般形"
aws eks list-clusters                                    # クラスターの一覧
aws elbv2 describe-load-balancers [--query '取り出す式']   # ロードバランサーの一覧
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/10-k8s/02-eks
SUFFIX=自分で決めた6文字 bash teardown.sh
aws eks list-clusters          # uitho-shift が出なければ消えている
aws elbv2 describe-load-balancers --query "LoadBalancers[].LoadBalancerName"   # k8s- で始まる ALB が残っていないか
```

!!! next "次の章"

    11章では、架空の「こだまEC」の夏のセールに向けて、何を見張るかを決めます。SLOとエラーバジェットを決め、CloudWatchで見張り、障害対応を練習します。
