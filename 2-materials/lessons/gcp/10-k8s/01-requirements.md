---
id: CG01-K8S-001
title: 要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト
level: クラウド
area: Kubernetes
required: true
time_min: 180
cost: 無料（手元で設計とプログラムを書く）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "GKE Autopilot overview"
    url: "https://cloud.google.com/kubernetes-engine/docs/concepts/autopilot-overview"
  - title: "Enterprise multi-tenancy best practices（GKE）"
    url: "https://cloud.google.com/kubernetes-engine/docs/best-practices/enterprise-multitenancy"
  - title: "Network Policies（Kubernetes）"
    url: "https://kubernetes.io/docs/concepts/services-networking/network-policies/"
  - title: "Resource Quotas（Kubernetes）"
    url: "https://kubernetes.io/docs/concepts/policy/resource-quotas/"
  - title: "Google Kubernetes Engine pricing"
    url: "https://cloud.google.com/kubernetes-engine/pricing"
---

# 要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- ヒアリングから、Kubernetesを選ぶ理由と、選ばない場合の案を説明できる
- テナントの分け方（名前空間・クラスタ・アプリの中）を、費用と分かれ方の強さで比べられる
- データ・通信・計算の量・Kubernetesの権限を、重ねて分ける設計ができる
- テナントの一覧から、名前空間・上限・通信の決まり・Deployment・HPAをプログラムで作れる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/10-k8s/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/10-k8s/data/tenants.yml` | 最初からある（テナントとプランの一覧） |
| `gcp/10-k8s/app/` | 最初からある（シフトくんのAPIと Dockerfile） |
| `gcp/10-k8s/01-requirements/design.yml` | 自分で作る（`CG01-K8S-001-H1`） |
| `gcp/10-k8s/01-requirements/render.py` | 自分で作る（`CG01-K8S-001-H2`） |
| `gcp/10-k8s/01-requirements/architecture.drawio` | 自分で描く（`CG01-K8S-001-D1`） |

## 案件の場面

!!! case "テナントが増える前に"

    **CTO 早瀬さん：** 1年で30社にしたいんです。今のやり方だと、テナントを足すたびに1日かかります。かもめ物流が朝にシフトを配ると、ひまわり保育園まで遅くなります。
    **先輩 真壁さん：** Kubernetesにすると、テナントごとの決まりを、同じ形の設定で並べられます。ただ、Kubernetesを入れること自体が目的ではありません。分け方と費用を比べてから決めましょう。
    **早瀬さん：** 病院の商談では、テナントのデータが本当に分かれているか、必ず聞かれます。

## まず想像で構成図を描こう　`CG01-K8S-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/10-k8s/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/10-k8s/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 2社の利用者の通信が、入口で振り分けられ、それぞれのテナントの API に届くまで
    - テナントごとに、データの置き場所と権限を分ける形
    - あるテナントが重くなっても、ほかのテナントに響かず、通信もできない決まり

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 2社の**利用者**は、それぞれのテナントの名前（himawari.shift.example など）で、**Gateway**（ロードバランサー）につなぐ
    2. Gatewayは、運営の名前空間に置き、**GKE Autopilot**のクラスタの中の、テナントごとの名前空間に振り分ける
    3. **tenant-himawariのAPI**（standard、1〜2台）と、**tenant-kamomeのAPI**（premium、1〜4台）は、別の名前空間で動く
    4. それぞれのAPIは、Workload Identityで、そのテナントの**Cloud Storageのバケット**だけを読み書きできる
    5. 名前空間の間の通信は、NetworkPolicyで拒否する。台数の上限は、プランごとに決める
    6. APIのイメージは、**Artifact Registry**に1つ置き、どのテナントも同じイメージを使う

### 確かめる

```bash
cd 1-workspace
python check.py CG01-K8S-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-K8S-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    名前空間で分けたクラスタは、**1つのビルを、テナントごとの部屋に分けたシェアオフィス**です。

    - 部屋（名前空間）ごとに、鍵（権限）と、使ってよい電気の量（ResourceQuota）が決まっている
    - 廊下から部屋に入れるのは、受付（ロードバランサ）を通った人と、同じ部屋の人だけ（NetworkPolicy）
    - 金庫（バケット）は部屋ごとに別で、その部屋の鍵でしか開かない（Workload Identity）

    **例えが合わないところ：** 本物のビルの壁は、どこも同じ厚さです。Kubernetesの分け方は、仕組みごとに強さが違い、設定し忘れた所だけ穴が開きます。だから、いくつもの仕組みを重ねます。

```mermaid
flowchart TB
  U["利用者<br>himawari.shift.example<br>kamome.shift.example"] --> G["Gateway<br>（運営の名前空間）"]
  subgraph C["GKE Autopilot のクラスタ"]
    G --> A1
    G --> B1
    subgraph A["tenant-himawari（standard）"]
      A1["API ×1〜2"]
    end
    subgraph B["tenant-kamome（premium）"]
      B1["API ×1〜4"]
    end
    A1 -. NetworkPolicy で拒否 .- B1
  end
  A1 --> BA[("バケット<br>himawari")]
  B1 --> BB[("バケット<br>kamome")]
  A1 -. 権限がない .- BB
```

## 仕組みを知ろう

### 1. Kubernetesを選ぶか

| 案 | 合うところ | 合わないところ |
|---|---|---|
| GKE Autopilot | テナントごとの決まりを、同じ形のマニフェストで並べられる。ノードの管理はGoogleに任せられる | Kubernetesの仕組みを学ぶ手間。クラスタの管理料金 |
| Cloud Run（テナントごとにサービス） | いちばん手軽。使った分だけの料金 | テナントをまたぐ決まり（通信の制限・上限）を、自分で組み合わせて作る |
| 今のまま（仮想マシン） | 今の手順が使える | 重いテナントの影響を止められない。テナントを足すたびに手作業 |

ヒアリングで、鳴海さんは「ノードの面倒までは見られない」と言っています。GKEには、ノードを自分で管理するStandardと、Googleの管理するAutopilotがあります。この案件ではAutopilotを選びます。Autopilotの料金は、ノードではなく、Podが求めた量（`requests`）で決まります。

### 2. テナントの分け方

| 分け方 | 分かれ方の強さ | 費用 | この案件では |
|---|---|---|---|
| テナントごとにクラスタ | いちばん強い | クラスタの管理料金だけで1つ月約$73。30社で約$2,200 | 病院が求めたら、その分の料金で提案する |
| テナントごとに名前空間 | 仕組みを重ねれば強くできる | クラスタ1つを分け合う | **これを選ぶ** |
| 1つのアプリで分け合う（データに tenant_id） | プログラムの誤り1つで、ほかのテナントが見える | いちばん安い | 選ばない |

GKEの料金には、請求先アカウントごとに毎月$74.40の無料枠があり、AutopilotかゾーンのStandardのクラスタ1つ分の管理料金がほぼ相殺されます（公式の料金ページ）。

### 3. 重ねて分ける

名前空間を分けただけでは、テナントは分かれません。名前空間は、ほかの仕組みを付ける**単位**です。

| 分けるもの | 仕組み | 付けないと |
|---|---|---|
| データ | テナントごとのバケットと、そのテナントのサービスアカウントだけへの権限 | どのPodからでも、全テナントのバケットが読める |
| 通信 | NetworkPolicy：入ってくる通信を既定で拒否し、同じ名前空間とロードバランサからだけ許す | どのテナントのPodからでも、ほかのテナントのAPIを呼べる |
| 計算の量 | ResourceQuota（名前空間の`requests`の合計）と、HPAの最大台数 | 1つのテナントが、クラスタの資源を使い切れる |
| Kubernetesの権限 | `automountServiceAccountToken: false` | 乗っ取られたPodが、Kubernetesの API を叩ける |
| コンテナ | root で動かさない、書き込めないファイルシステム、権限（capabilities）を外す | 乗っ取られたときの被害が大きくなる |

NetworkPolicyでは、**ロードバランサからの通信**も許す必要があります。Google Cloudのロードバランサとヘルスチェックは、`35.191.0.0/16`と`130.211.0.0/22`からPodに届きます。ここを許さないと、全テナントのAPIに外から届かなくなります（02で確かめます）。

### 4. requests と limits

| 項目 | 意味 | この案件 |
|---|---|---|
| `requests` | 必ず確保する量。置き場所の計算と、Autopilotの料金の元 | CPU 250m・メモリ 256Mi |
| `limits` | 使ってよい上限。メモリを超えると、コンテナは止められる | メモリ 256Mi |

ResourceQuotaで`requests.cpu`の合計を決めると、`requests`を書いていないPodは作れなくなります。書き忘れに備えて、LimitRangeで既定の値も決めます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>テナント | SaaSを使うお客さま（会社）の単位。データや設定をテナントごとに分ける |
| <span class="term-star">★</span>名前空間（Namespace） | クラスタの中を区切る単位。権限・上限・通信の決まりを付ける |
| ☆ResourceQuota | 名前空間の中で使える資源の合計の上限 |
| ☆NetworkPolicy | Podに入ってくる・出ていく通信を、Podのラベルや送信元の範囲で許す決まり |
| ☆HPA（Horizontal Pod Autoscaler） | CPUの使い方などを見て、Podの台数を増やしたり減らしたりする仕組み |
| ☆マルチテナント | 1つの仕組みを、いくつものテナントで分け合うこと |

## 自分で書いてみよう　`CG01-K8S-001-H1`

**作るファイル：** `gcp/10-k8s/01-requirements/design.yml`

<!-- design:gcp/10-k8s/01-requirements/design.yml -->
**`design.yml`の設計**

1. `problem`：今と1年後のテナントの数、`goals`（3つ）。
2. `platform`：`choice`（GKEの動かし方）・`why`（2つ以上）・`alternatives`（`cloud_run`・`compute_engine`）。
3. `tenancy`：`model`・`why`・`alternatives`（`cluster_per_tenant`・`shared_app`）。
4. `isolation`：`data`・`network`・`resources`・`kubernetes_api`・`container`。それぞれ何で分けるか。
5. `scaling`：`metric`・`target_utilization`・`max_replicas`（プランごと）。
6. `deploy`：`strategy`・`max_unavailable`・`readiness`・`rollback`。
7. `cost`：クラスタの管理料金・Pod・ロードバランサ・1か月の合計（ドル）。
<!-- /design -->

費用は、東京のAutopilotの料金（CPU 1個1時間$0.0571、メモリ1GiB1時間$0.0063215）で見積もります。Pod 1つ（CPU 250m・メモリ 256Mi・一時ストレージ 1GiB）は1時間約$0.016です。値段は変わるので、公式の料金ページで確かめます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-K8S-001-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`render.py`に、テナント（使うお店）ごとのKubernetesのマニフェストを作るプログラムを書きます。`Deployment`の環境変数`BUCKET`には、`uitho-shift-<id>-<プロジェクトIDの最後の6文字>`の形で、そのテナントのバケットの名前を入れます。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 右から分ける（`rsplit`） | `render`で、バケットの名前に使うプロジェクトIDの最後の6文字を取り出す |

`render.py`を書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 右から分ける：rsplit

**目的：** バケットの名前は世界中で重なってはいけないので、プロジェクトIDの最後の部分を付けます。プロジェクトIDには`-`がいくつも入るので、右から1回だけ区切って、最後の部分を取り出します。

`文字列.rsplit("-", 1)`は、**右から**1回だけ区切ります（`split`は左から）。プロジェクトIDの最後の部分を取り出すのに使います。`[-1]`は最後の要素、`[-6:]`は最後の6文字です。

```pycon
>>> "uitho-demo-7c2e10".split("-", 1)
['uitho', 'demo-7c2e10']
>>> "uitho-demo-7c2e10".rsplit("-", 1)
['uitho-demo', '7c2e10']
>>> "uitho-demo-7c2e10".rsplit("-", 1)[-1][-6:]
'7c2e10'
>>> "my-long-project-1234567".rsplit("-", 1)[-1][-6:]
'234567'
```

試し終わったら、`exit()`で対話モードを終わります。

## 自分で書いてみよう　`CG01-K8S-001-H2`

**作るファイル：** `gcp/10-k8s/01-requirements/render.py`

<!-- design:gcp/10-k8s/01-requirements/render.py -->
**`render.py`の設計**

1. `render(t, plan, image, project)`：テナント1つ分のマニフェスト（辞書）のリストを返す。
    - `Namespace`：名前は`tenant-<id>`。ラベル`shift.example/tenant`・`shift.example/plan`
    - `ResourceQuota`：プランの`cpu_quota`・`memory_quota`を、`requests`（メモリは`limits`も）の上限に。Pod の数は最大台数＋2
    - `LimitRange`：`requests`の既定（CPU 250m・メモリ 256Mi）と、メモリの`limits`の既定
    - `NetworkPolicy` 2つ：入ってくる通信をすべて拒否するもの。同じ名前空間のPodと、ロードバランサの範囲（8080番だけ）から許すもの
    - `ServiceAccount`：`api`
    - `Deployment`：`maxUnavailable: 0`・`maxSurge: 1`。サービスアカウント`api`、トークンは渡さない。`requests`・`limits`、`/readyz`と`/healthz`の確かめ、コンテナを固くする設定。環境変数`TENANT`・`BUCKET`（`uitho-shift-<id>-<プロジェクトIDの最後の6文字>`）
    - `Service`：80番で受けて、Podの8080番へ
    - `HorizontalPodAutoscaler`：1台から、プランの最大台数まで。CPU 60%
2. `main`：`tenants.yml`を読み、テナントごとに`<出力フォルダ>/<id>.yaml`へ書き出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-K8S-001-H2
cd gcp/10-k8s/01-requirements
python render.py ../data/tenants.yml img:v1 uitho-cloud-xxxxxx out
```

```text
out/himawari.yaml：9個
out/kamome.yaml：9個
```

テナントを足すときは、`tenants.yml`に1社分を足して、もう一度`render.py`を動かすだけです。早瀬さんの「設定ファイルを1つ書けば終わる」に応えられます。

!!! question "考えてみよう　`CG01-K8S-001-Q1`"

    商談中の病院から「テナントごとにクラスタを分けてほしい」と言われました。

    - 名前空間で分ける今の設計と比べて、クラスタを分けると、何が強くなりますか。何が大変になりますか。
    - 30社のうち病院だけクラスタを分けるとき、`render.py`と運用の手順は、どう変わりますか。

!!! question "考えてみよう　`CG01-K8S-001-Q2`"

    NetworkPolicyで、入ってくる通信だけを制限しました。出ていく通信（egress）は制限していません。

    - 出ていく通信を制限しないと、どんな危険が残りますか。
    - 出ていく通信を制限するとき、APIが動くために許さなければならない行き先は何ですか。

## Claudeと答え合わせしよう

```text
CG01-K8S-001-H1
design.yml を見て、テナントの分け方と、重ねて分ける仕組みに抜けがないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - Kubernetesを入れることは目的ではない。ほかの案と、手間・費用・分かれ方の強さで比べて決める
    - 名前空間は、ほかの仕組みを付ける単位。データ・通信・計算の量・権限を重ねて分ける
    - テナントの設定はプログラムで作る。テナントを足すのは、一覧に1行足すだけにする

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `render.py`のYAMLが1つのファイルにまとまらない | `yaml.safe_dump_all`で、`---`で区切って書き出す |
| 日本語が`\u…`になる | `allow_unicode=True`を付ける |
| ResourceQuotaを付けたら、Podが作られない | `requests`を書いたか。LimitRangeで既定の値を決めたか |

## 片付け

このレッスンでは、クラウドに何も作っていません。

!!! next "次のレッスン"

    次は、GKE Autopilotのクラスタを作り、2つのテナントのAPIを動かします。テナントのデータと通信が、本当に分かれているかを確かめます。
