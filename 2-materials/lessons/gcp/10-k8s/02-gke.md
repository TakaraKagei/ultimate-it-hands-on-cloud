---
id: CG01-K8S-002
title: GKE Autopilotで動かす：Workload Identity・NetworkPolicy・Gatewayでテナントを分ける
level: クラウド
area: Kubernetes
required: true
time_min: 180
cost: 約30円（クラスタとPodとロードバランサを1時間ほど。クラスタの管理料金は無料枠で相殺）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Create an Autopilot cluster"
    url: "https://cloud.google.com/kubernetes-engine/docs/how-to/creating-an-autopilot-cluster"
  - title: "Authenticate to Google Cloud APIs from GKE workloads（Workload Identity Federation for GKE）"
    url: "https://cloud.google.com/kubernetes-engine/docs/how-to/workload-identity"
  - title: "Deploying Gateways（GKE）"
    url: "https://cloud.google.com/kubernetes-engine/docs/how-to/deploying-gateways"
  - title: "Configure Gateway resources using Policies（HealthCheckPolicy）"
    url: "https://cloud.google.com/kubernetes-engine/docs/how-to/configure-gateway-resources"
  - title: "Firewall rules for health checks（Cloud Load Balancing）"
    url: "https://cloud.google.com/load-balancing/docs/health-check-concepts#ip-ranges"
---

# GKE Autopilotで動かす：Workload Identity・NetworkPolicy・Gatewayでテナントを分ける

## このページでできるようになること

- GKE Autopilotのクラスタを作り、01のマニフェストを使ってテナントのAPIを動かせる
- Workload Identity Federation for GKEで、テナントのサービスアカウントだけにバケットの権限を渡せる
- テナントのPodの中から、ほかのテナントのデータと通信に届かないことを確かめられる
- Gatewayを運営の名前空間に置き、ホスト名でテナントのAPIに振り分けられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/10-k8s/app/`・`data/` | 最初からある |
| `gcp/10-k8s/01-requirements/render.py` | 01で作ったもの |
| `gcp/10-k8s/02-gke/setup.sh`・`gateway.yaml`・`routes.py`・`teardown.sh` | 自分で作る（`CG01-K8S-002-H1`） |
| `gcp/10-k8s/02-gke/isolation.py`・`results.yml` | 自分で作る（`CG01-K8S-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1時間で約30円。Pod 2つ（1時間約$0.03）とロードバランサ。クラスタの管理料金（1時間$0.10）は、GKEの無料枠で相殺される |
| かかる時間 | 書くのに約1時間半、作って確かめて消すのに約1時間（クラスタの作成に約4分、削除に約7分） |
| 必要なもの | gcloud CLIと`kubectl`（`gcloud components install kubectl gke-gcloud-auth-plugin`）。PythonのPyYAML |
| 作るもの | クラスタ`uitho-shift`、リポジトリ`uitho-shift`、バケット`uitho-shift-<テナント>-<6文字>`。ラベル`project=uitho-cloud` |
| 権限 | GKE・Artifact Registry・Cloud Build・Cloud Storageを使う権限、バケットのIAMを変える権限 |

!!! warning "その日のうちに消す"

    クラスタとロードバランサは、置いているだけで料金がかかります。確かめ終わったら、`teardown.sh`で必ず消します。

!!! mydiagram "今回作るアーキテクチャ"

    10章の最初のレッスンで描いた自分の構成図（`gcp/10-k8s/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（クラスタ・Artifact Registry・Gateway・テナントごとのバケット）です
    - 図の名前空間の間に、NetworkPolicy で拒否する線を描き足そう

## 案件の場面

!!! case "本当に分かれているか"

    **先輩 真壁さん：** 01の設計で、GKE Autopilotに2つのテナントを載せよう。動いたら、ひまわり保育園のPodの中から、かもめ物流のデータとAPIに手を伸ばしてみる。
    **CTO 早瀬さん：** 病院に見せられるように、試した結果を残してください。
    **真壁さん：** 入口は、運営の名前空間に1つだけ置こう。テナントの名前空間からは、自分のホスト名の道（HTTPRoute）だけを足せるようにする。

## まずイメージをつかもう

!!! analogy "例えると"

    Workload Identity Federationは、**部屋ごとの社員証**です。

    - 部屋（名前空間）の中の人（Pod）は、その部屋の社員証（Kubernetesのサービスアカウント）を持っている
    - 金庫（バケット）の前の守衛（IAM）は、社員証の部屋の名前を見て、開けるかを決める
    - 合鍵（サービスアカウントのキー）を配らないので、なくす心配がない

    **例えが合わないところ：** 本物の社員証は人が持ち歩きますが、ここではPodが動くたびに、短い時間だけ使えるトークンが自動で渡されます。

```mermaid
sequenceDiagram
  participant P as Pod（tenant-himawari、KSA api）
  participant M as GKE のメタデータサーバー
  participant S as Cloud Storage
  P->>M: トークンをください
  M-->>P: tenant-himawari/api の身分のトークン（短い時間だけ有効）
  P->>S: himawari のバケットを読む
  S-->>P: 200（権限あり）
  P->>S: kamome のバケットを読む
  S-->>P: 403（権限なし）
```

## 仕組みを知ろう

### 1. Autopilotのクラスタ

`gcloud container clusters create-auto`で作ります。Autopilotでは、次のものが最初から有効です。

| 機能 | この案件での役割 |
|---|---|
| Workload Identity Federation for GKE | Podに、KSAの身分のトークンを渡す |
| GKE Dataplane V2 | NetworkPolicyを効かせる |
| Gateway API | Gatewayで入口を作る |
| ノードの自動の追加・更新 | Podを置く場所がなければ、ノードを足す |

Podを置く場所がないと、Autopilotはノードを足してから置きます。この教材では、最初のPodが準備できるまで約1分半かかりました。

### 2. テナントのバケットの権限

Workload Identity Federation for GKEでは、Googleのサービスアカウントを作らずに、KSAそのものにIAMの権限を渡せます。KSAは、次の形の「principal」で指定します。

```text
principal://iam.googleapis.com/projects/プロジェクト番号/locations/global/workloadIdentityPools/プロジェクトID.svc.id.goog/subject/ns/tenant-himawari/sa/api
```

名前空間とKSAの名前が入っているので、`tenant-himawari`の`api`にだけ権限が付きます。APIは、メタデータサーバーからトークンをもらい、ライブラリを使わずにCloud StorageのREST APIで読みます（`app/app.py`）。

### 3. イメージはCloud Buildで作る

`gcloud builds submit`で、ソースをCloud Buildに送ってイメージを作ります。手元のDockerの設定（`~/.docker/config.json`）を変えずに、Artifact Registryへ入れられます。

### 4. Gatewayで入口を作る

| もの | 置く場所 | 役割 |
|---|---|---|
| `Gateway` | 運営の名前空間`shift-gateway` | ロードバランサを1つ作る。HTTPRouteを付けてよい名前空間を、ラベルで限る |
| `HTTPRoute` | テナントの名前空間 | ホスト名`<id>.shift.example`を、そのテナントのServiceへ送る |
| `HealthCheckPolicy` | テナントの名前空間 | ロードバランサのヘルスチェックに、`/readyz`を見させる |

`gatewayClassName`は`gke-l7-global-external-managed`（グローバルの外部アプリケーションロードバランサ）です。ロードバランサは、Podに直接送ります（コンテナネイティブの負荷分散）。そのため、01のNetworkPolicyで許したロードバランサの範囲から、通信がPodに届きます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>Workload Identity Federation for GKE | Podに、KSAの身分でGoogle CloudのAPIを使わせる仕組み。キーを配らない |
| ☆KSA（Kubernetesのサービスアカウント） | Kubernetesの中での、Podの身分 |
| ☆Gateway API | Kubernetesで入口（ロードバランサ）を表す仕組み。Gatewayと、道（HTTPRoute）を分けて持てる |
| ☆コンテナネイティブの負荷分散 | ロードバランサが、ノードを経由せずにPodへ直接送ること |

## 自分で書いてみよう　`CG01-K8S-002-H1`

**作るファイル：** `gcp/10-k8s/02-gke/setup.sh`・`gateway.yaml`・`routes.py`・`teardown.sh`

<!-- design:gcp/10-k8s/02-gke/setup.sh -->
**`setup.sh`の設計**

1. プロジェクトID・プロジェクト番号・バケットに付ける6文字（プロジェクトIDの最後の部分）を決める。GKEのAPIを有効にする。
2. Artifact Registryのリポジトリ`uitho-shift`を作り、`gcloud builds submit ../app`でイメージ`api:v1`を作る。
3. Autopilotのクラスタ`uitho-shift`を東京に作り（ラベル付き）、`get-credentials`で`kubectl`から使えるようにする。
4. `tenants.yml`のテナントごとに：
    - バケット`uitho-shift-<id>-<6文字>`を作る（公開を防ぐ、バケット単位の権限、ラベル`tenant=<id>`）
    - `shifts/<id>.json`を`shifts.json`として入れる
    - `tenant-<id>`の`api`のprincipalに、`roles/storage.objectViewer`を渡す
5. 最後に`IMAGE=…`を表示する。
<!-- /design -->

<!-- design:gcp/10-k8s/02-gke/gateway.yaml -->
**`gateway.yaml`の設計**

1. 名前空間`shift-gateway`。
2. `Gateway`：名前`shift`、クラス`gke-l7-global-external-managed`、HTTPの80番。HTTPRouteを付けてよいのは、ラベル`shift.example/tenant`を持つ名前空間だけ。
<!-- /design -->

<!-- design:gcp/10-k8s/02-gke/routes.py -->
**`routes.py`の設計**

1. `route(t)`：テナント`t`の`HTTPRoute`と`HealthCheckPolicy`を返す。
    - `HTTPRoute`：`shift-gateway`の`shift`に付ける。ホスト名`<t>.shift.example`を、Service`api`の80番へ
    - `HealthCheckPolicy`：8080番の`/readyz`を見る
2. `main`：`tenants.yml`の全テナント分を、YAMLで標準出力に出す。
<!-- /design -->

<!-- design:gcp/10-k8s/02-gke/teardown.sh -->
**`teardown.sh`の設計**

1. **先に**`gateway.yaml`のものを消す（クラスタを先に消すと、ロードバランサの残ることがある）。
2. クラスタ、テナントのバケット、リポジトリを消す。
3. 転送ルールなどが残っていないかを表示する。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-K8S-002-H1
```

## 作って確かめよう

```bash title="一般形"
kubectl wait --for=condition=状態 種類/名前 -n 名前空間 --timeout=時間   # その状態になるまで待つ
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/10-k8s/02-gke
bash setup.sh                       # 約5分
P=$(gcloud config get-value project)
python ../01-requirements/render.py ../data/tenants.yml \
  asia-northeast1-docker.pkg.dev/${P}/uitho-shift/api:v1 ${P} out
kubectl apply -f out/
kubectl wait --for=condition=Available deploy/api -n tenant-himawari --timeout=600s
```

`${P}`のように、変数を`{}`で囲みます。zshでは`$P:u`のような書き方が、変数の修飾子として読まれてしまうためです。

### コンソールで見る

Google Cloudコンソールの「Kubernetes Engine」→「ワークロード」を開くと、`tenant-himawari`と`tenant-kamome`の`api`が並んでいます。「名前空間」で絞り込むと、テナントごとに見られます。

### テナントが分かれているかを確かめる

<!-- design:gcp/10-k8s/02-gke/isolation.py -->
**`isolation.py`の設計**（テナントのPodの中で動かす）

1. `bucket(read, name)`：`read(name, "shifts.json")`で読めたら200、`HTTPError`ならその状態コードを返す。
2. `reach(url, timeout=3)`：URLに届けば状態コードとミリ秒、届かなければ0とミリ秒を返す。
3. `main`：`/app`の`app.read_object`で、自分のバケットと、ほかのテナントのバケットを読む。ほかのテナントのAPI（`http://api.<名前空間>.svc.cluster.local/healthz`）に届くかを試す。結果を1行のJSONで出す。
<!-- /design -->

```bash title="一般形"
kubectl exec -n 名前空間 deploy/名前 -i -- コマンド   # 動いているコンテナの中で、コマンドを実行する
```

```bash
SUF=${P##*-}
kubectl exec -n tenant-himawari deploy/api -i -- \
  python - uitho-shift-himawari-${SUF} uitho-shift-kamome-${SUF} tenant-kamome < isolation.py
```

```text
{"own_bucket": 200, "other_bucket": 403, "other_api": 0, "other_api_ms": 3101}
```

自分のバケットは読め、かもめ物流のバケットは403で読めません。かもめ物流のAPIには、3秒待っても届きません。

!!! note "自分の名前空間のAPIに届くかを確かめるとき"

    この教材では、APIのPodから、自分の名前空間のService（`http://api`）を呼ぶと届きませんでした。同じ名前空間に別のPodを置いて呼ぶと、200が返りました。確かめるときは、確かめるためのPodを別に置きます。

    ```bash title="一般形"
    kubectl run 名前 -n 名前空間 --image=イメージ --restart=Never [-- コマンド]   # Pod を1つだけ動かす
    ```

    ```bash
    kubectl run client -n tenant-himawari --image=asia-northeast1-docker.pkg.dev/${P}/uitho-shift/api:v1 \
      --restart=Never --command -- sleep 600
    ```

### 入口を作る

```bash
python routes.py ../data/tenants.yml > out/routes.yaml
kubectl apply -f gateway.yaml -f out/routes.yaml
kubectl get gateway shift -n shift-gateway -w      # ADDRESS に IP が出るまで約3分
IP=$(kubectl get gateway shift -n shift-gateway -o jsonpath='{.status.addresses[0].value}')
curl -H "Host: kamome.shift.example" http://$IP/shifts
```

この教材では、Gatewayを作ってから外から200が返るまで、約4分40秒かかりました。

| ホスト名 | 結果 |
|---|---|
| `himawari.shift.example` | 200（ひまわり保育園のシフト） |
| `kamome.shift.example` | 200（かもめ物流のシフト） |
| `unknown.shift.example` | 404 |

### ロードバランサの範囲を許さないと

かもめ物流のNetworkPolicyから、ロードバランサの範囲の許可を外してみます。

```bash title="一般形"
kubectl patch 種類 名前 -n 名前空間 --type=json -p '変更の内容'   # 動いている設定の一部だけを変える
```

```bash
kubectl patch networkpolicy allow-same-namespace-and-lb -n tenant-kamome \
  --type=json -p='[{"op":"remove","path":"/spec/ingress/1"}]'
curl -H "Host: kamome.shift.example" http://$IP/shifts
```

```text
upstream connect error or disconnect/reset before headers. reset reason: connection timeout
```

すぐに503になり、1分ほどで`no healthy upstream`に変わりました。ヘルスチェックも届かなくなったためです。`kubectl apply -f out/kamome.yaml`で戻すと、約5秒で200に戻りました。**全テナントに同じ決まりを付けるので、ここを間違えると全テナントが止まります。**

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-K8S-002-H2
```

<!-- design:gcp/10-k8s/02-gke/results.yml -->
**`results.yml`の設計**

1. `timings_seconds`：`cluster_create`・`first_pod_ready`・`gateway_address`・`gateway_first_200`・`teardown`。
2. `isolation`：`own_bucket`・`other_bucket`・`other_api`・`same_namespace_from_other_pod`。
3. `gateway`：`host_routing`（ホスト名ごとの状態コード）と、`without_lb_rule`（許可を外したときの様子と、戻るまでの秒数）。
4. `observations`：気づいたこと（2つ以上）。
<!-- /design -->

!!! question "考えてみよう　`CG01-K8S-002-Q1`"

    ひまわり保育園のPodが乗っ取られたとします。

    - この設計で、乗っ取った人ができないことは何ですか。データ・通信・Kubernetesの権限に分けて答えてください。
    - それでもできてしまうことは何ですか。どう減らしますか。

!!! question "考えてみよう　`CG01-K8S-002-Q2`"

    Gatewayを、テナントごとに1つずつ置く案もあります。

    - 運営の名前空間に1つだけ置く今の設計と比べて、費用と運用はどう違いますか。
    - テナントの名前空間から、勝手に別のテナントのホスト名のHTTPRouteを作られたら、どうなりますか。どう防ぎますか。

## Claudeと答え合わせしよう

```text
CG01-K8S-002-H2
results.yml を見て、病院の担当者に「テナントのデータは分かれている」と説明するとき、何を見せればよいか一緒に考えてください。
```

!!! essential "ここが大事"

    - Workload Identity Federationで、テナントのKSAにだけ権限を渡す。キーは配らない
    - 分かれているかは、テナントのPodの中から、実際に手を伸ばして確かめる
    - NetworkPolicyでは、ロードバランサとヘルスチェックの範囲も許す。間違えると全テナントが止まる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `kubectl`で`gke-gcloud-auth-plugin`がないと言われる | `gcloud components install gke-gcloud-auth-plugin`を実行したか |
| Podがずっと`Pending` | `kubectl describe pod`のイベントを見る。Autopilotがノードを足すのを待つ（1〜2分） |
| バケットが403で読めない（自分のテナントでも） | principalの名前空間とKSAの名前、プロジェクト番号が合っているか |
| Gatewayに IP が付かない | `kubectl describe gateway`のイベントを見る。HTTPRouteの名前空間にラベルがあるか |
| 外から`no healthy upstream` | NetworkPolicyでロードバランサの範囲を許したか。`/readyz`が200を返すか |

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/10-k8s/02-gke
bash teardown.sh                    # 約8分半
```

03でも同じクラスタを使います。続けて03に進むときは、03の最後に消します。

!!! next "次のレッスン"

    次は、負荷をかけて台数が増えるかを確かめ、止めずに入れ替えます。壊れた版に入れ替えたときに、どう戻すかも試します。
