---
id: CA01-K8S-002
title: EKS Auto Modeで動かす：Pod Identity・NetworkPolicy・ALBでテナントを分ける
level: クラウド
area: Kubernetes
required: true
time_min: 180
cost: 1時間あたり約55円（クラスタ・ノード・NATゲートウェイ・ALB）。作って確かめて消すまでで約100円
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Create an EKS Auto Mode cluster"
    url: "https://docs.aws.amazon.com/eks/latest/userguide/create-auto.html"
  - title: "Learn how EKS Pod Identity grants pods access to AWS services"
    url: "https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html"
  - title: "Create an IngressClass to configure an Application Load Balancer（EKS Auto Mode）"
    url: "https://docs.aws.amazon.com/eks/latest/userguide/auto-configure-alb.html"
  - title: "Use Network Policies with EKS Auto Mode"
    url: "https://docs.aws.amazon.com/eks/latest/userguide/auto-net-pol.html"
  - title: "Amazon EKS pricing"
    url: "https://aws.amazon.com/eks/pricing/"
---

# EKS Auto Modeで動かす：Pod Identity・NetworkPolicy・ALBでテナントを分ける

## このページでできるようになること

- TerraformでVPCとEKS Auto Modeのクラスタを作り、01のマニフェストでテナントのAPIを動かせる
- EKS Pod Identityで、テナントのサービスアカウントだけにバケットの権限を渡せる
- テナントのPodの中から、ほかのテナントのデータと通信に届かないことを確かめられる
- 1つのALBを分け合い、ホスト名でテナントのAPIに振り分けられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/10-k8s/app/`・`data/` | 最初からある |
| `aws/10-k8s/01-requirements/render.py` | 01で作ったもの |
| `aws/10-k8s/02-eks/infra/`・`ingress-class.yaml`・`ingress.py`・`setup.sh`・`teardown.sh` | 自分で作る（`CA01-K8S-002-H1`） |
| `aws/10-k8s/02-eks/isolation.py`・`results.yml` | 自分で作る（`CA01-K8S-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1時間あたり約$0.35（約55円）。クラスタ$0.10、NATゲートウェイ約$0.062、ノード、ALB。EKSのクラスタには無料枠がない |
| かかる時間 | 書くのに約1時間半、作って確かめて消すのに約1時間（クラスタの作成に約11分、削除に約4分） |
| 必要なもの | AWS CLI・Terraform・`kubectl`・Docker（buildx）。PythonのPyYAML |
| 作るもの | VPC、クラスタ`uitho-shift`、ECRのリポジトリ`uitho-shift`、バケット`uitho-shift-<テナント>-<6文字>`、IAMロール`uitho-shift-*`。タグ`project=uitho-cloud` |
| 権限 | EKS・EC2（VPC）・IAMのロールを作る権限、ECR・S3 |

!!! warning "その日のうちに消す"

    クラスタとNATゲートウェイとALBは、置いているだけで料金がかかります。確かめ終わったら、`teardown.sh`で必ず消します。

!!! mydiagram "今回作るアーキテクチャ"

    10章の最初のレッスンで描いた自分の構成図（`aws/10-k8s/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（VPC・クラスタ・ECR・テナントごとのバケットとロール）です
    - 図の名前空間の間に、NetworkPolicy で拒否する線を描き足そう

## 案件の場面

!!! case "本当に分かれているか"

    **先輩 真壁さん：** 01の設計で、EKS Auto Modeに2つのテナントを載せよう。動いたら、ひまわり保育園のPodの中から、かもめ物流のデータとAPIに手を伸ばしてみる。
    **CTO 早瀬さん：** 病院に見せられるように、試した結果を残してください。
    **真壁さん：** 入口のALBは1つにして、テナントごとのIngressで道を足そう。

## まずイメージをつかもう

!!! analogy "例えると"

    EKS Pod Identityは、**部屋ごとの社員証**です。

    - 部屋（名前空間）の中の人（Pod）は、その部屋の社員証（Kubernetesのサービスアカウント）を持っている
    - 受付（Pod Identityのエージェント）が、社員証の部屋と名前を見て、その部屋用の鍵（IAMロールの一時的な認証情報）を渡す
    - 合鍵（アクセスキー）を配らないので、なくす心配がない

    **例えが合わないところ：** 本物の鍵はずっと使えますが、ここで渡される認証情報は、短い時間で使えなくなり、自動で取り直されます。

```mermaid
sequenceDiagram
  participant P as Pod（tenant-himawari、SA api）
  participant A as Pod Identity のエージェント（ノードの上）
  participant E as EKS
  participant S as S3
  P->>A: 認証情報をください（boto3 が自動で）
  A->>E: tenant-himawari/api に結び付いたロールは？
  E-->>A: uitho-shift-tenant-himawari の一時的な認証情報
  A-->>P: 認証情報
  P->>S: himawari のバケットを読む
  S-->>P: 200（権限あり）
  P->>S: kamome のバケットを読む
  S-->>P: 403（権限なし）
```

## 仕組みを知ろう

### 1. EKS Auto Modeのクラスタ

Terraformの`aws_eks_cluster`では、次の3つを有効にします。

- `compute_config`
- `kubernetes_network_config.elastic_load_balancing`
- `storage_config.block_storage`

すると、次のものをAWSが管理します。

| 機能 | この案件での役割 |
|---|---|
| ノードの自動の追加・更新 | Podの`requests`から、要るノードを足す。この教材では約20秒で1台足された |
| ロードバランサの管理 | Ingressから、ALBを作る |
| Pod Identityのエージェント | Podに、IAMロールの一時的な認証情報を渡す |
| ネットワーク（VPC CNI） | PodにVPCのIPを付ける。NetworkPolicyを効かせる（設定で有効にする） |

ただし、**metrics-serverは入っていません**。HPAはPodのCPUの使い方をmetrics-serverから読むので、EKSのアドオン`metrics-server`を足します。足さないと、HPAは`FailedGetResourceMetric`のまま動きません。

### 2. VPC

| サブネット | 置くもの | 目印のタグ |
|---|---|---|
| 公開（`10.40.0.0/24`・`10.40.1.0/24`） | ALB・NATゲートウェイ | `kubernetes.io/role/elb = 1` |
| 非公開（`10.40.16.0/20`・`10.40.32.0/20`） | ノードとPod | `kubernetes.io/role/internal-elb = 1` |

Auto Modeは、目印のタグで、ALBを置くサブネットを選びます。PodもVPCのIPを使うので、非公開のサブネットは広めにとります。NATゲートウェイは、費用を抑えるため1つにしました（本番では、アベイラビリティゾーンごとに置きます）。

### 3. テナントのバケットの権限

テナントごとに、次の3つをTerraformのモジュール（`modules/tenant`）で作ります。テナントの一覧（`tenants.yml`）を`for_each`で回すので、テナントを足すと、この3つも増えます。

| もの | 中身 |
|---|---|
| IAMロール | 信頼するのは`pods.eks.amazonaws.com`だけ。そのテナントのバケットの`s3:GetObject`だけを許す |
| Pod Identityの関連付け | クラスタ・名前空間`tenant-<id>`・サービスアカウント`api`を、そのロールに結び付ける |
| バケット | 公開を防ぐ。`shifts.json`を入れておく |

APIは、boto3でS3を読みます（`app/app.py`）。boto3は、Pod Identityが入れた環境変数から、自動で認証情報をもらいます。アプリにキーを書く必要はありません。

### 4. ALBで入口を作る

| もの | 置く場所 | 役割 |
|---|---|---|
| `IngressClassParams`・`IngressClass` | クラスタ全体 | インターネット向けのALB。`group.name`が同じIngressは、1つのALBを分け合う |
| `Ingress` | テナントの名前空間 | ホスト名`<id>.shift.example`を、そのテナントのServiceへ送る。ヘルスチェックは`/readyz` |

ALBは、PodのIPに直接送ります（ipターゲット、既定）。そのため、01のNetworkPolicyで許した公開のサブネットの範囲から、通信がPodに届きます。

!!! warning "IngressClassParamsに自分のタグを書かない"

    この教材では、`IngressClassParams`の`tags`に`project=uitho-cloud`を書きました。すると、ALBは作られたのに、リスナーのルールを作るところで`AccessDenied`になりました。Auto Modeの管理ポリシー（`AmazonEKSLoadBalancingPolicy`）は、決まったタグしか付けられないためです。ALBには、Auto Modeが`eks:eks-cluster-name`のタグを付けるので、それでクラスタのものと分かります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>EKS Pod Identity | Podに、サービスアカウントに結び付けたIAMロールの一時的な認証情報を渡す仕組み。キーを配らない |
| ☆EKS Auto Mode | ノード・ロードバランサ・ストレージなどの管理を、AWSに任せるEKSの動かし方 |
| ☆Ingress | Kubernetesで、外からの入口の道（ホスト名・パス）を表すもの。EKSではALBになる |
| ☆アドオン | EKSに足せる部品。metrics-serverなど |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、EKSのクラスタと、テナント（使うお店）ごとのバケットとロールを作ります。テナントの一覧は`tenants.yml`に書きます。

- `eks.tf`：クラスタと、ノードを作る
- `tenants.tf`：`tenants.yml`を読み、テナントごとに`modules/tenant`を呼ぶ
- `modules/tenant/`：テナントのバケットと`shifts.json`、読む権限のロール、Podとロールの関連付けを作る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | yamldecode：YAMLのファイルを、値にする | `tenants.tf`で、`tenants.yml`を読む |
| 2 | マップを作るfor式 | `tenants.tf`で、テナントの一覧を`id`のマップにして、`for_each`へ渡す |
| 3 | module：まとまりを部品にして、くり返し使う | `modules/tenant/`と、それを呼ぶ`tenants.tf` |
| 4 | filemd5 | `modules/tenant/`で、`shifts.json`が変わったときだけアップロードし直す |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/10-k8s
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/10-k8s
```

### 1. yamldecode：YAMLのファイルを、値にする

**目的：** テナントの一覧は、Kubernetesのマニフェストを作る01の`render.py`でも使う`tenants.yml`にあります。Terraformでも、同じファイルを読んで使います。

`yamldecode(文字列)`は、YAMLの文字列を、Terraformのマップやリストにします。`file`と組み合わせると、YAMLのファイルを読めます。

```text title="aws/try/10-k8s/tenants.yml"
tenants:
  - id: himawari
    plan: standard
  - id: kamome
    plan: premium
```

```console
$ terraform console
> yamldecode(file("${path.module}/tenants.yml")).tenants
[
  {
    "id" = "himawari"
    "plan" = "standard"
  },
  {
    "id" = "kamome"
    "plan" = "premium"
  },
]
> yamldecode(file("${path.module}/tenants.yml")).tenants[0].id
"himawari"
> exit
```

### 2. マップを作るfor式

**目的：** `for_each`には、リストではなくマップを渡します。テナントのリストから、`id`をキーにしたマップを作ります。

`{ for 名前 in リスト : キーの式 => 値の式 }`は、リストから**マップ**を作るfor式です（06章の`[for …]`はリストを作りました）。テナントの一覧から、`id`をキーとするマップを作ると、`for_each`へ渡せます。

```console
$ terraform console
> { for t in yamldecode(file("${path.module}/tenants.yml")).tenants : t.id => t.plan }
{
  "himawari" = "standard"
  "kamome" = "premium"
}
> exit
```

### 3. module：まとまりを部品にして、くり返し使う

**目的：** テナントごとに、バケット・ロール・関連付けの3つを同じ形で作ります。3つをまとめて部品にし、テナントの数だけ呼びます。

テナントごとに、バケット・ロール・関連付けの3つを作ります。この「3つのまとまり」を、**モジュール**という部品にします。モジュールは、`.tf`の入ったフォルダです。

- 部品の側（`modules/tenant/`）：`variable`で入力を受け取り、`resource`を作り、`output`で値を返す
- 使う側：`module "名前" { source = "フォルダ"  入力の名前 = 値 }`。`for_each`も使える
- 部品の`output`は、`module.名前["キー"].出力の名前`で使う

```hcl title="一般形"
module "名前" {
  source     = "./フォルダ"      # 部品（.tf の入ったフォルダ）の場所
  入力の名前 = 値                # 部品の variable に渡す
}
# 部品の output を使うとき：module.名前.出力の名前（for_each なら module.名前["キー"].出力の名前）
```

小さなモジュールを作って試します。

```bash
mkdir -p modules/greet
```

```hcl title="aws/try/10-k8s/modules/greet/main.tf"
variable "id" {
  type = string
}

resource "terraform_data" "bucket" {
  input = "uitho-${var.id}-shifts"
}

output "bucket" {
  value = terraform_data.bucket.output
}
```

```hcl title="aws/try/10-k8s/main.tf"
module "tenant" {
  source   = "./modules/greet"
  for_each = toset(["himawari", "kamome"])
  id       = each.key
}

output "buckets" {
  value = { for k, m in module.tenant : k => m.bucket }
}
```

モジュールを足したり変えたりしたら、`terraform init`をやり直します。`plan`すると、モジュールの中のリソースに、`module.tenant["キー"]`の印が付いています。

```text
$ terraform plan
Terraform will perform the following actions:

  # module.tenant["himawari"].terraform_data.bucket will be created
  + resource "terraform_data" "bucket" {
      + id     = (known after apply)
      + input  = "uitho-himawari-shifts"
      + output = (known after apply)
    }

  # module.tenant["kamome"].terraform_data.bucket will be created
  + resource "terraform_data" "bucket" {
      + id     = (known after apply)
      + input  = "uitho-kamome-shifts"
      + output = (known after apply)
    }

Plan: 2 to add, 0 to change, 0 to destroy.
```

`{ for k, m in マップ : … }`のように名前を2つ書くと、マップのキーと値を両方取り出せます。

### 4. filemd5

**目的：** `shifts.json`の中身を直したら、S3にアップロードし直したいものです。中身から作った指紋を渡して、変わったときだけアップロードさせます。

`filemd5(パス)`は、ファイルの中身から指紋（MD5）を作ります。S3のオブジェクトの`etag`に入れると、ファイルの中身が変わったときだけ、Terraformがアップロードし直します（05章の`filebase64sha256`と同じ考え方です）。

## 自分で書いてみよう　`CA01-K8S-002-H1`

**作るファイル：** `aws/10-k8s/02-eks/infra/`（Terraform）・`ingress-class.yaml`・`ingress.py`・`setup.sh`・`teardown.sh`

<!-- design:aws/10-k8s/02-eks/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`
    - `providers.tf`（東京、既定のタグ`project=uitho-cloud`・`lesson=10-k8s`）
    - `backend.tf`（S3、キー`10-k8s/eks.tfstate`）
    - `variables.tf`（`suffix`）
2. `network.tf`：VPC`10.40.0.0/16`、公開と非公開のサブネットを2つずつ（目印のタグ付き）、インターネットゲートウェイ、NATゲートウェイ1つ、経路表。
3. `eks.tf`：
    - クラスタのロール（`AmazonEKSClusterPolicy`のほか、Auto Modeの`Compute`・`BlockStorage`・`LoadBalancing`・`Networking`のポリシー）
    - ノードのロール（`AmazonEKSWorkerNodeMinimalPolicy`・`AmazonEC2ContainerRegistryPullOnly`）
    - `aws_eks_cluster`：Auto Modeを有効にし、ノードプール`general-purpose`。サブネットは非公開のもの
    - ECRのリポジトリ（版の上書きを禁止、push時にスキャン）と、アドオン`metrics-server`
4. `tenants.tf`：`tenants.yml`を読み、テナントごとに`modules/tenant`を呼ぶ。出力：クラスタ名・リポジトリのURL・バケット。
5. `modules/tenant/`：バケット（公開を防ぐ）と`shifts.json`、IAMロールと読む権限、Pod Identityの関連付け。
<!-- /design -->

<!-- design:aws/10-k8s/02-eks/ingress-class.yaml -->
**`ingress-class.yaml`の設計**

1. `IngressClassParams`：名前`shift`、`scheme: internet-facing`、`group.name: uitho-shift`。`tags`は書かない。
2. `IngressClass`：名前`shift`、`controller: eks.amazonaws.com/alb`、上のパラメータを使う。
3. `ConfigMap`（`kube-system`の`amazon-vpc-cni`）：`enable-network-policy-controller: "true"`。
<!-- /design -->

<!-- design:aws/10-k8s/02-eks/ingress.py -->
**`ingress.py`の設計**

1. `ingress(t)`：テナント`t`の`Ingress`を返す。名前空間`tenant-<t>`、クラス`shift`、ホスト名`<t>.shift.example`をService`api`の80番へ。注釈`alb.ingress.kubernetes.io/healthcheck-path: /readyz`。
2. `main`：`tenants.yml`の全テナント分を、YAMLで標準出力に出す。
<!-- /design -->

<!-- design:aws/10-k8s/02-eks/setup.sh -->
**`setup.sh`の設計**（`SUFFIX`と`TFSTATE`を環境変数で受け取る）

1. `terraform init`・`apply`。出力からリポジトリのURLとクラスタ名を読み、`aws eks update-kubeconfig`。
2. イメージ`v1`がなければ、`docker buildx build --platform linux/amd64`で作ってpushする（MacのApple シリコンでも、ノードに合わせてamd64で作る）。
3. `kubectl apply -f ingress-class.yaml`。
4. 01の`render.py`でテナントのマニフェストを作ってapplyし、`ingress.py`の出力もapplyする。
<!-- /design -->

<!-- design:aws/10-k8s/02-eks/teardown.sh -->
**`teardown.sh`の設計**

1. **先に**、すべてのIngressを消し、ALBが消えるのを待つ（ALBはKubernetesが作ったもので、Terraformは知らない。残っていると、VPCを消すところで失敗することがある）。
2. `terraform destroy`。
3. `kubectl`の接続先（コンテキスト）を消す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-K8S-002-H1
```

## 作って確かめよう

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/10-k8s/02-eks
SUFFIX=自分で決めた6文字 TFSTATE=状態を置くバケット bash setup.sh     # 約15分
kubectl get pods -A -l app=api
```

この教材では、クラスタの作成に約11分、applyしてから最初のPodが準備できるまで約40秒かかりました。Podが`1/1 Running`になれば、Pod IdentityでS3のバケットを読めています（`/readyz`がバケットを読むため）。

### HPAが動いているか

```bash
kubectl get hpa -A
```

```text
NAMESPACE         NAME   REFERENCE        TARGETS       MINPODS   MAXPODS   REPLICAS
tenant-himawari   api    Deployment/api   cpu: 0%/60%   1         2         1
tenant-kamome     api    Deployment/api   cpu: 0%/60%   1         4         1
```

`TARGETS`が`<unknown>`なら、metrics-serverのアドオンが入っているかを確かめます。

### コンソールで見る

AWSマネジメントコンソールの「Elastic Kubernetes Service」→「クラスター」→`uitho-shift`を開きます。「リソース」タブの「ワークロード」で、`tenant-himawari`と`tenant-kamome`の`api`が見られます。「アクセス」タブの「Pod Identity の関連付け」に、テナントごとのロールが並んでいます。

### テナントが分かれているかを確かめる

<!-- design:aws/10-k8s/02-eks/isolation.py -->
**`isolation.py`の設計**（テナントのPodの中で動かす）

1. `bucket(read, name)`：`read(name, "shifts.json")`で読めたら200を返す。boto3の失敗（`ClientError`）なら、`e.response["ResponseMetadata"]["HTTPStatusCode"]`を返す。
2. `reach(url, timeout=3)`：URLに届けば状態コードとミリ秒、届かなければ0とミリ秒を返す。
3. `main`：`/app`の`app.read_object`で、自分のバケットと、ほかのテナントのバケットを読む。ほかのテナントのAPI（`http://api.<名前空間>.svc.cluster.local/healthz`）に届くかを試す。結果を1行のJSONで出す。
<!-- /design -->

```bash title="一般形"
kubectl exec -n 名前空間 deploy/名前 -i -- コマンド   # 動いているコンテナの中で、コマンドを実行する
```

```bash
kubectl exec -n tenant-himawari deploy/api -i -- \
  python - uitho-shift-himawari-${SUFFIX} uitho-shift-kamome-${SUFFIX} tenant-kamome < isolation.py
```

```text
{"own_bucket": 200, "other_bucket": 403, "other_api": 0, "other_api_ms": 3015}
```

自分のバケットは読め、かもめ物流のバケットは403で読めません。かもめ物流のAPIには、3秒待っても届きません。

### NetworkPolicyが効いているかを確かめる

「届かない」のが、本当にNetworkPolicyのおかげかを確かめます。確かめるためのPodを、ひまわり保育園の名前空間に置きます。

```bash title="一般形"
kubectl run 名前 -n 名前空間 --image=イメージ --restart=Never [-- コマンド]   # Pod を1つだけ動かす
```

```bash
kubectl run client -n tenant-himawari --image=<リポジトリのURL>:v1 --restart=Never \
  --overrides='{"spec":{"securityContext":{"runAsNonRoot":true,"runAsUser":10001}}}' \
  --command -- sleep 600
kubectl delete networkpolicy -n tenant-kamome --all       # かもめ物流の決まりを外す
kubectl exec -n tenant-himawari client -- python -c \
  "import urllib.request as u; print(u.urlopen('http://api.tenant-kamome.svc.cluster.local/healthz', timeout=3).status)"
kubectl apply -f out/tenants/kamome.yaml                   # 戻す
```

| かもめ物流のNetworkPolicy | ひまわり保育園の Pod から |
|---|---|
| あり | 届かない（3秒で時間切れ） |
| 外した | 200（18ミリ秒） |
| 戻した | 届かない |

`kubectl run`には`requests`を書いていません。それでもPodが作れるのは、01のLimitRangeが既定の値を付けるからです。

### 入口を作る

```bash
kubectl get ingress -A        # ADDRESS に ALB のアドレスが出るまで待つ
A=$(kubectl get ingress api -n tenant-kamome -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')
curl -H "Host: kamome.shift.example" http://$A/shifts
```

この教材では、Ingressを作ってから外から200が返るまで、約3分かかりました。

| ホスト名 | 結果 |
|---|---|
| `himawari.shift.example` | 200（ひまわり保育園のシフト） |
| `kamome.shift.example` | 200（かもめ物流のシフト） |
| ALBのアドレスのまま | 404（どの道にも合わない） |

### ALBの範囲を許さないと

かもめ物流のNetworkPolicyから、ALBのサブネットの許可を外してみます。

```bash title="一般形"
kubectl patch 種類 名前 -n 名前空間 --type=json -p '変更の内容'   # 動いている設定の一部だけを変える
```

```bash
kubectl patch networkpolicy allow-same-namespace-and-lb -n tenant-kamome \
  --type=json -p='[{"op":"remove","path":"/spec/ingress/1"}]'
curl -s -o /dev/null -w "%{http_code} %{time_total}\n" -H "Host: kamome.shift.example" http://$A/shifts
```

```text
504 10.07
```

すぐに、10秒待ってから504（Gateway Timeout）が返るようになりました。ターゲットグループを見ると、Podは`unhealthy`（`Target.Timeout`）です。すべてのターゲットがunhealthyになっても、ALBは送り続けるため、504になります。`kubectl apply -f out/tenants/kamome.yaml`で戻すと、約5秒で200に戻りました。**全テナントに同じ決まりを付けるので、ここを間違えると全テナントが止まります。**

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-K8S-002-H2
```

<!-- design:aws/10-k8s/02-eks/results.yml -->
**`results.yml`の設計**

1. `timings_seconds`：`cluster_create`・`first_pod_ready`・`alb_first_200`・`teardown`。
2. `isolation`：`own_bucket`・`other_bucket`・`other_api`・`same_namespace_from_other_pod`・`without_network_policy`。
3. `alb`：`host_routing`（ホスト名ごとの状態コード）と、`without_lb_rule`（許可を外したときの様子と、戻るまでの秒数）。
4. `observations`：気づいたこと（2つ以上）。
<!-- /design -->

!!! question "考えてみよう　`CA01-K8S-002-Q1`"

    ひまわり保育園のPodが乗っ取られたとします。

    - この設計で、乗っ取った人ができないことは何ですか。データ・通信・Kubernetesの権限に分けて答えてください。
    - それでもできてしまうことは何ですか。どう減らしますか。

!!! question "考えてみよう　`CA01-K8S-002-Q2`"

    ALBを、テナントごとに1つずつ置く案もあります（Ingressの`group`を分ける）。

    - 1つのALBを分け合う今の設計と比べて、費用と運用はどう違いますか。
    - テナントの名前空間に、勝手に別のテナントのホスト名のIngressを作られたら、どうなりますか。どう防ぎますか。

## Claudeと答え合わせしよう

```text
CA01-K8S-002-H2
results.yml を見て、病院の担当者に「テナントのデータは分かれている」と説明するとき、何を見せればよいか一緒に考えてください。
```

!!! essential "ここが大事"

    - EKS Pod Identityで、テナントのサービスアカウントにだけロールを結び付ける。キーは配らない
    - 分かれているかは、テナントのPodの中から、実際に手を伸ばして確かめる。外したときと比べると、何が守っているかが分かる
    - NetworkPolicyでは、ALBのサブネットの範囲も許す。間違えると全テナントが止まる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| HPAの`TARGETS`が`<unknown>` | metrics-serverのアドオンを足したか |
| Ingressに ADDRESS が付かない | `kubectl describe ingress`のイベントを見る。公開のサブネットに`kubernetes.io/role/elb`のタグがあるか |
| Ingressのイベントに`AccessDenied`（`CreateRule`など） | `IngressClassParams`に`tags`を書いていないか |
| バケットが403で読めない（自分のテナントでも） | Pod Identityの関連付けの名前空間とサービスアカウントの名前が合っているか |
| `terraform destroy`でVPCやサブネットが消せない | Ingressを先に消したか。ALBとそのセキュリティグループが残っていないか |

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/10-k8s/02-eks
SUFFIX=自分で決めた6文字 bash teardown.sh                    # 約4分
```

03でも同じクラスタを使います。続けて03に進むときは、03の最後に消します。

!!! next "次のレッスン"

    次は、負荷をかけて台数が増えるかを確かめ、止めずに入れ替えます。壊れた版に入れ替えたときに、どう戻すかも試します。
