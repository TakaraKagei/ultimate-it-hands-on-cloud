---
id: CA01-K8S-001
title: 要件と設計：Kubernetesを選ぶ理由・テナントの分け方・テナントごとのマニフェスト
level: クラウド
area: Kubernetes
required: true
time_min: 180
cost: 無料（手元で設計とプログラムを書く）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Automate cluster infrastructure with EKS Auto Mode"
    url: "https://docs.aws.amazon.com/eks/latest/userguide/automode.html"
  - title: "EKS Best Practices Guide：Tenant Isolation"
    url: "https://docs.aws.amazon.com/eks/latest/best-practices/tenant-isolation.html"
  - title: "Network Policies（Kubernetes）"
    url: "https://kubernetes.io/docs/concepts/services-networking/network-policies/"
  - title: "Resource Quotas（Kubernetes）"
    url: "https://kubernetes.io/docs/concepts/policy/resource-quotas/"
  - title: "Amazon EKS pricing"
    url: "https://aws.amazon.com/eks/pricing/"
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
| `aws/10-k8s/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `aws/10-k8s/data/tenants.yml` | 最初からある（テナントとプランの一覧） |
| `aws/10-k8s/app/` | 最初からある（シフトくんのAPIと Dockerfile） |
| `aws/10-k8s/01-requirements/design.yml` | 自分で作る（`CA01-K8S-001-H1`） |
| `aws/10-k8s/01-requirements/render.py` | 自分で作る（`CA01-K8S-001-H2`） |
| `aws/10-k8s/01-requirements/architecture.drawio` | 自分で描く（`CA01-K8S-001-D1`） |

## 案件の場面

!!! case "テナントが増える前に"

    **CTO 早瀬さん：** 1年で30社にしたいんです。今のやり方だと、テナントを足すたびに1日かかります。かもめ物流が朝にシフトを配ると、ひまわり保育園まで遅くなります。
    **先輩 真壁さん：** Kubernetesにすると、テナントごとの決まりを、同じ形の設定で並べられます。ただ、Kubernetesを入れること自体が目的ではありません。分け方と費用を比べてから決めましょう。
    **早瀬さん：** 病院の商談では、テナントのデータが本当に分かれているか、必ず聞かれます。

## まず想像で構成図を描こう　`CA01-K8S-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `aws/10-k8s/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「AWS」と検索し、「AWS 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py aws/10-k8s/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、AWSの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 2社の利用者の通信が、入口で振り分けられ、それぞれのテナントの API に届くまで
    - テナントごとに、データの置き場所と権限を分ける形
    - あるテナントが重くなっても、ほかのテナントに響かず、通信もできない決まり

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 2社の**利用者**は、それぞれのテナントの名前（himawari.shift.example など）で、**ALB**につなぐ
    2. ALBは、KubernetesのIngressの決まりで、**EKS Auto Mode**のクラスタの中の、テナントごとの名前空間に振り分ける
    3. **tenant-himawariのAPI**（standard、1〜2台）と、**tenant-kamomeのAPI**（premium、1〜4台）は、別の名前空間で動く
    4. それぞれのAPIは、EKS Pod Identityで、そのテナントの**S3のバケット**だけを読み書きできる
    5. 名前空間の間の通信は、NetworkPolicyで拒否する。台数の上限は、プランごとに決める
    6. APIのイメージは、**ECR**に1つ置き、どのテナントも同じイメージを使う

### 確かめる

```bash
cd 1-workspace
python check.py CA01-K8S-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CA01-K8S-001-D1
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
    - 金庫（バケット）は部屋ごとに別で、その部屋の鍵でしか開かない（EKS Pod Identity）

    **例えが合わないところ：** 本物のビルの壁は、どこも同じ厚さです。Kubernetesの分け方は、仕組みごとに強さが違い、設定し忘れた所だけ穴が開きます。だから、いくつもの仕組みを重ねます。

```mermaid
flowchart TB
  U["利用者<br>himawari.shift.example<br>kamome.shift.example"] --> G["ALB<br>（Ingress で振り分け）"]
  subgraph C["EKS Auto Mode のクラスタ"]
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
| EKS Auto Mode | テナントごとの決まりを、同じ形のマニフェストで並べられる。ノードとロードバランサの管理はAWSに任せられる | Kubernetesの仕組みを学ぶ手間。クラスタの料金 |
| ECS（Fargate、テナントごとにサービス） | Kubernetesより覚えることが少ない。30社までなら有力 | テナントをまたぐ決まり（通信の制限など）を、セキュリティグループとタスクロールで組み合わせて作る |
| 今のまま（仮想マシン） | 今の手順が使える | 重いテナントの影響を止められない。テナントを足すたびに手作業 |

ヒアリングで、鳴海さんは「ノードの面倒までは見られない」と言っています。EKSでは、ノードを自分で用意する（マネージドノードグループなど）こともできます。この案件では、ノードの選び方・更新・修理をAWSに任せる**EKS Auto Mode**を選びます。

Auto Modeの料金は、クラスタの料金に、ノード（EC2）の料金と、Auto Modeの管理料金（ノードの大きさごと）を足したものです。Podの`requests`から、Auto Modeが要るノードの大きさと数を決めます。

### 2. テナントの分け方

| 分け方 | 分かれ方の強さ | 費用 | この案件では |
|---|---|---|---|
| テナントごとにクラスタ | いちばん強い | クラスタの料金だけで1つ月約$73。30社で約$2,200 | 病院が求めたら、その分の料金で提案する |
| テナントごとに名前空間 | 仕組みを重ねれば強くできる | クラスタ1つを分け合う | **これを選ぶ** |
| 1つのアプリで分け合う（データに tenant_id） | プログラムの誤り1つで、ほかのテナントが見える | いちばん安い | 選ばない |

EKSのクラスタの料金は、1つ1時間$0.10（標準サポートの版のとき）です。無料枠はありません（公式の料金ページ）。

### 3. 重ねて分ける

名前空間を分けただけでは、テナントは分かれません。名前空間は、ほかの仕組みを付ける**単位**です。

| 分けるもの | 仕組み | 付けないと |
|---|---|---|
| データ | テナントごとのバケットとIAMロール。EKS Pod Identityで、そのテナントのサービスアカウントだけに結び付ける | どのPodからでも、全テナントのバケットが読める |
| 通信 | NetworkPolicy：入ってくる通信を既定で拒否し、同じ名前空間とロードバランサからだけ許す | どのテナントのPodからでも、ほかのテナントのAPIを呼べる |
| 計算の量 | ResourceQuota（名前空間の`requests`の合計）と、HPAの最大台数 | 1つのテナントが、クラスタの資源を使い切れる |
| Kubernetesの権限 | `automountServiceAccountToken: false` | 乗っ取られたPodが、Kubernetesの API を叩ける |
| コンテナ | root で動かさない、書き込めないファイルシステム、権限（capabilities）を外す | 乗っ取られたときの被害が大きくなる |

NetworkPolicyでは、**ロードバランサからの通信**も許す必要があります。この案件のALBは、公開のサブネット（`10.40.0.0/24`・`10.40.1.0/24`）に置かれ、PodのIPに直接送ります。ここを許さないと、全テナントのAPIに外から届かなくなります（02で確かめます）。

VPC全体（`10.40.0.0/16`）を許すのは、まちがいです。EKSでは、PodもVPCのIPを使います。VPC全体を許すと、ほかのテナントのPodからの通信まで許してしまいます。

### 4. requests と limits

| 項目 | 意味 | この案件 |
|---|---|---|
| `requests` | 必ず確保する量。置き場所の計算と、Auto Modeが選ぶノードの元 | CPU 250m・メモリ 256Mi |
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

## 自分で書いてみよう　`CA01-K8S-001-H1`

**作るファイル：** `aws/10-k8s/01-requirements/design.yml`

<!-- design:aws/10-k8s/01-requirements/design.yml -->
**`design.yml`の設計**

1. `problem`：今と1年後のテナントの数、`goals`（3つ）。
2. `platform`：`choice`（EKSの動かし方）・`why`（2つ以上）・`alternatives`（`ecs_fargate`・`ec2`）。
3. `tenancy`：`model`・`why`・`alternatives`（`cluster_per_tenant`・`shared_app`）。
4. `isolation`：`data`・`network`・`resources`・`kubernetes_api`・`container`。それぞれ何で分けるか。
5. `scaling`：`metric`・`target_utilization`・`max_replicas`（プランごと）。
6. `deploy`：`strategy`・`max_unavailable`・`readiness`・`rollback`。
7. `cost`：クラスタの料金（`cluster_fee_usd`）・ノード・NATゲートウェイ・ロードバランサ・1か月の合計（`month_usd`、ドル）。
<!-- /design -->

費用は、クラスタ（1時間$0.10）・ノード・NATゲートウェイ（1時間約$0.062）・ALBを足して見積もります。この案件では月約$218で、予算の月2万円をやや超えます。見積もりで予算を超えたら、隠さずに伝え、減らす案（NATゲートウェイの代わりにVPCエンドポイント、ECSと比べ直す）を一緒に出します。値段は変わるので、公式の料金ページで確かめます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-K8S-001-H1
```

## 自分で書いてみよう　`CA01-K8S-001-H2`

**作るファイル：** `aws/10-k8s/01-requirements/render.py`

<!-- design:aws/10-k8s/01-requirements/render.py -->
**`render.py`の設計**

1. `render(t, plan, image, suffix)`：テナント1つ分のマニフェスト（辞書）のリストを返す。`suffix`は、バケットの名前に付ける自分で決めた6文字。
    - `Namespace`：名前は`tenant-<id>`。ラベル`shift.example/tenant`・`shift.example/plan`
    - `ResourceQuota`：プランの`cpu_quota`・`memory_quota`を、`requests`（メモリは`limits`も）の上限に。Pod の数は最大台数＋2
    - `LimitRange`：`requests`の既定（CPU 250m・メモリ 256Mi）と、メモリの`limits`の既定
    - `NetworkPolicy` 2つ：入ってくる通信をすべて拒否するもの。同じ名前空間のPodと、ALBのサブネットの範囲（8080番だけ）から許すもの
    - `ServiceAccount`：`api`
    - `Deployment`：`maxUnavailable: 0`・`maxSurge: 1`。サービスアカウント`api`、トークンは渡さない。`requests`・`limits`、`/readyz`と`/healthz`の確かめ、コンテナを固くする設定。環境変数`TENANT`・`BUCKET`（`uitho-shift-<id>-<suffix>`）・`AWS_REGION`
    - `Service`：80番で受けて、Podの8080番へ
    - `HorizontalPodAutoscaler`：1台から、プランの最大台数まで。CPU 60%
2. `main`：`tenants.yml`を読み、テナントごとに`<出力フォルダ>/<id>.yaml`へ書き出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-K8S-001-H2
cd aws/10-k8s/01-requirements
python render.py ../data/tenants.yml img:v1 abc123 out
```

```text
out/himawari.yaml：9個
out/kamome.yaml：9個
```

テナントを足すときは、`tenants.yml`に1社分を足して、もう一度`render.py`を動かすだけです。早瀬さんの「設定ファイルを1つ書けば終わる」に応えられます。

!!! question "考えてみよう　`CA01-K8S-001-Q1`"

    商談中の病院から「テナントごとにクラスタを分けてほしい」と言われました。

    - 名前空間で分ける今の設計と比べて、クラスタを分けると、何が強くなりますか。何が大変になりますか。
    - 30社のうち病院だけクラスタを分けるとき、`render.py`と運用の手順は、どう変わりますか。

!!! question "考えてみよう　`CA01-K8S-001-Q2`"

    NetworkPolicyで、入ってくる通信だけを制限しました。出ていく通信（egress）は制限していません。

    - 出ていく通信を制限しないと、どんな危険が残りますか。
    - 出ていく通信を制限するとき、APIが動くために許さなければならない行き先は何ですか。

## Claudeと答え合わせしよう

```text
CA01-K8S-001-H1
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

    次は、EKS Auto Modeのクラスタを作り、2つのテナントのAPIを動かします。テナントのデータと通信が、本当に分かれているかを確かめます。
