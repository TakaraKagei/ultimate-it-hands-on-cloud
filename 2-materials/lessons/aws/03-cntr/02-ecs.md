---
id: CA01-CNTR-002
title: ECS on Fargateで作る：ECR・ALB・2つのロール
level: クラウド
area: コンテナのAPI
required: true
time_min: 240
cost: 約12円／時間（Fargate 2タスク、ALB、パブリックIPv4 4つ）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Amazon ECS task execution IAM role"
    url: "https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task_execution_IAM_role.html"
  - title: "Amazon ECS task IAM role"
    url: "https://docs.aws.amazon.com/AmazonECS/latest/developerguide/task-iam-roles.html"
  - title: "Pass Secrets Manager secrets through Amazon ECS environment variables"
    url: "https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html"
  - title: "How the Amazon ECS deployment circuit breaker detects failures"
    url: "https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html"
  - title: "Scan images for software vulnerabilities in Amazon ECR"
    url: "https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-scanning.html"
  - title: "AWS Fargate pricing"
    url: "https://aws.amazon.com/fargate/pricing/"
---

# ECS on Fargateで作る：ECR・ALB・2つのロール

## このページでできるようになること

- ECR・ECS on Fargate・ALB・DynamoDBを、Terraformで組み立てられる
- 実行ロールとタスクロールの違いを説明し、それぞれに最小の権限を付けられる
- 秘密を、ECSが起動のときに取り出して渡す形にできる
- 失敗するデプロイを自動で戻す仕組み（サーキットブレーカー）を試し、その限界を説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/03-cntr/app/` | 01で作った`Dockerfile`と、アプリ（ヘルスチェックは`/health`） |
| `aws/03-cntr/02-ecs/infra/` | 自分で作る（`CA01-CNTR-002-H1`）：12個の`.tf` |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1時間で約12円（Fargate ARM64 0.25 vCPU・0.5GB 2タスク、ALB、パブリックIPv4 4つ）。DynamoDB・Secrets Manager・ECRは少額 |
| かかる時間 | `apply`に約2.5分（ALBが約2分）。`destroy`に約3分 |
| 必要な権限 | 00章の練習用の権限 |
| 作るもの | 約31個のリソース |
| 気をつけること | ECSのサービスを作る前に、ECRにイメージを置いておく。2回に分けて`apply`する |

!!! mydiagram "今回作るアーキテクチャ"

    03章の最初のレッスンで描いた自分の構成図（`aws/03-cntr/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（ECR・ALB・ECS on Fargate・DynamoDB・Secrets Manager）です
    - 図に、タスクのロールと実行のロールを描き分けよう。どの矢印に、どちらのロールが要るかも書きこもう

## 案件の場面

!!! case "AWSでも動かす"

    **先輩 真壁さん：** ECSには**ロールが2つ**ある。どちらに何の権限を付けるかが、このレッスンの大事なところだよ。
    **あなた：** イメージは手元のMacでarm64のまま作って、FargateのARM64で動かします。

## まずイメージをつかもう

!!! analogy "例えると"

    ECSの2つのロールは、**引っ越し業者**と**住む人**の鍵の違いです。

    - 実行ロール：引っ越し業者の鍵。荷物（イメージ）を倉庫（ECR）から運び込み、郵便受け（ログ）を用意し、金庫の暗証番号（秘密）を住む人に渡す。引っ越しが終われば使わない
    - タスクロール：住む人の鍵。暮らしのあいだ、自分の部屋（DynamoDBのテーブル）にだけ入れる

    **例えが合わないところ：** 本物の引っ越しと違い、ECSはタスクを起動するたびに、毎回「引っ越し」をします。

```mermaid
flowchart LR
  U["利用者"] -->|"80"| ALB["ALB"]
  ALB -->|"8080（ALBのSGからだけ）"| T1["タスク（1a）"]
  ALB --> T2["タスク（1c）"]
  subgraph EX["実行ロール（起動のとき）"]
    ECR["ECR から取得"]
    LOG["ログを用意"]
    SEC["Secrets Manager<br>から秘密"]
  end
  EX -.-> T1
  T1 -->|"タスクロール<br>PutItem・Query"| DDB[("DynamoDB")]
  T1 -. "ゲートウェイ型<br>エンドポイント" .- DDB
```

## 仕組みを知ろう

### 1. 2つのロール

| ロール | だれが使うか | 付ける権限 |
|---|---|---|
| 実行ロール（`execution_role_arn`） | ECSのエージェント（タスクを起動する側） | `AmazonECSTaskExecutionRolePolicy`（ECRからの取得、ログ）と、その秘密の`GetSecretValue` |
| タスクロール（`task_role_arn`） | コンテナの中のアプリ | DynamoDBのそのテーブルへの`PutItem`・`Query` |

アプリが秘密を自分で読むわけではないので、タスクロールには`GetSecretValue`を付けません。

### 2. 秘密の渡し方

タスク定義の`secrets`に、秘密のARNを書きます。ECSが起動のときに取り出して、環境変数`QR_SECRET`にします。`environment`に書くと、タスク定義にそのまま残り、`DescribeTaskDefinition`の権限がある人に見えます。

秘密の値は、`ephemeral`のリソース（`random_password`）と、書き込み専用の属性`secret_string_wo`で作り、状態ファイルに残しません。

### 3. 2回に分けて作る

ECSのサービスは、イメージが取得できないと起動に失敗し続けます。先にECRのリポジトリだけを作り、イメージを置いてから、残りを作ります。

```bash
terraform apply -target=aws_ecr_repository.api -var image_tag=$TAG
# docker build --platform linux/arm64 ... && docker push ...
terraform apply -var image_tag=$TAG
```

### 4. サーキットブレーカー

`deployment_circuit_breaker`で`rollback = true`にすると、新しいタスクが起動に失敗し続けたとき、前のタスク定義に自動で戻します。ECSのドキュメントによると、失敗とみなす回数は「希望するタスク数×50%」で、**最小3回**です。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>タスク定義（Task definition） | コンテナのイメージ・CPU・メモリ・環境変数・秘密・ロールをまとめた設計図 |
| <span class="term-star">★</span>実行ロールとタスクロール | 実行ロールはECSがタスクを起動するため、タスクロールはアプリが動くあいだに使う |
| ☆サーキットブレーカー（ECS） | デプロイの失敗を見つけて、自動で止めたり戻したりする仕組み |
| ☆イメージスキャン | イメージの中のパッケージに、知られた脆弱性がないかを調べる仕組み |

!!! question "考えてみよう　`CA01-CNTR-002-Q1`"

    タスク定義で`readonlyRootFilesystem = true`にしています。

    - これで防げることは何ですか。
    - アプリが一時ファイルを書く必要があるときは、どうすればよいですか。

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`に10個の`.tf`ファイルを書き、コンテナをECS（Fargate）で動かす仕組みを作ります。`network.tf`では、2つのゾーンに公開サブネットを1つずつ作り、ゾーンの名前の最後の文字（`a`・`c`）をサブネットの名前に付けます。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 文字列の一部を取り出す（`substr`） | `network.tf`で、ゾーンの名前の最後の1文字をサブネットの名前に使う |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/03-cntr
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/03-cntr
```

**目的：** サブネットの名前を`uitho-public-a`のようにすると、どのゾーンのものか一目で分かります。`network.tf`は、`ap-northeast-1a`のようなゾーンの名前から、最後の1文字だけを取り出して名前に使います。

`substr(文字列, 始まり, 長さ)`は、文字列の一部を取り出す関数です。始まりにマイナスの数を書くと、後ろから数えます。設計では、ゾーンの名前の最後の1文字（`a`や`c`）を、サブネットの名前に使います。`terraform console`で試します。

```console
$ terraform console
> substr("ap-northeast-1c", -1, 1)
"c"
> substr("ap-northeast-1c", 0, 2)
"ap"
> "uitho-public-${substr("ap-northeast-1a", -1, 1)}"
"uitho-public-a"
> exit
```

## 自分で書いてみよう　`CA01-CNTR-002-H1`

**作るファイル：** `aws/03-cntr/02-ecs/infra/`の12個

<!-- design:aws/03-cntr/02-ecs/infra -->
**`infra/`の設計**

1. `versions.tf`（`aws`と`random`、Terraform 1.11以上）・`backend.tf`（`key = "03-cntr/terraform.tfstate"`）・`providers.tf`。
2. `variables.tf`：`name`・`vpc_cidr`・`azs`・`image_tag`（既定なし、latestを`validation`で禁止）・`desired_count`（2以上）。
3. `network.tf`：VPC、インターネットゲートウェイ、公開サブネット2つ、ルートテーブル、DynamoDBのゲートウェイ型のエンドポイント。
4. `security.tf`：ALB←0.0.0.0/0:80、ALB→タスク:8080、タスク←ALB:8080、タスク→0.0.0.0/0:443。
5. `ecr.tf`：`IMMUTABLE`・`scan_on_push`・ライフサイクルポリシー（新しい10個）。
6. `data.tf`：
    - DynamoDBのテーブル（`PAY_PER_REQUEST`、`member_id`と`checked_at`、ポイントインタイムリカバリ）
    - `ephemeral "random_password"`、Secrets Managerの秘密と`secret_string_wo`
7. `iam.tf`：実行ロール（管理ポリシーと、その秘密の`GetSecretValue`）とタスクロール（そのテーブルの`PutItem`・`Query`・`DescribeTable`）。
8. `alb.tf`：ALB、ターゲットグループ（`target_type = "ip"`、`/health`）、HTTPのリスナー。
9. `ecs.tf`：
    - ロググループ（90日）、クラスター
    - タスク定義（`ARM64`、256/512、`readonlyRootFilesystem`、`secrets`、`awslogs`）
    - サービス（`desired_count`、`deployment_minimum_healthy_percent = 100`、サーキットブレーカー、公開サブネットと`assign_public_ip`）
10. `outputs.tf`：`url`・`repository_url`・`cluster`・`service`・`secret_arn`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-CNTR-002-H1
```

### 作って確かめる

```bash title="一般形"
git rev-parse --short=けた数 HEAD                     # 今のコミットの番号（短い形）
aws ecr get-login-password | docker login --username AWS --password-stdin レジストリ   # ECR にログインする
docker push リポジトリ:タグ                           # イメージをレジストリに送る
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/03-cntr/02-ecs/infra
TAG=$(git rev-parse --short=12 HEAD)
terraform init -backend-config="bucket=自分の状態ファイルのバケット"
terraform apply -target=aws_ecr_repository.api -var image_tag=$TAG
REPO=$(terraform output -raw repository_url)
aws ecr get-login-password | docker login --username AWS --password-stdin ${REPO%%/*}
docker build --platform linux/arm64 -t $REPO:$TAG ../../app
docker push $REPO:$TAG
terraform apply -var image_tag=$TAG
```

実際の結果です。リポジトリを作り、イメージを置くまで約15秒、残りの30個を作るのに140秒（ALBが2分12秒）でした。タスクは2つのゾーンで動き、ALBのヘルスチェックに通りました。

```text
$ aws ecs describe-tasks ... --query 'tasks[].[availabilityZone,lastStatus]'
ap-northeast-1c  RUNNING
ap-northeast-1a  RUNNING
$ curl -s -XPOST $URL/checkins -H 'Content-Type: application/json' -d '{"member_id":"M0001","gym":"kichijoji","token":"..."}'
{"member_id": "M0001", "gym": "kichijoji", "checked_at": "2026-12-23T05:47:06+09:00"} 201
$ aws logs tail /ecs/uitho-checkin --since 5m --format short
2026-12-22T20:46:55 {"method": "GET", "path": "/health", "status": 200, "latency_ms": 0, "version": "v2-12230539", "severity": "INFO"}
```

秘密は、状態ファイルに残っていませんでした。

```text
{'secret_string': '', 'secret_string_wo': None, 'secret_string_wo_version': 1}
```

**イメージスキャンの結果**

ECRに置くと、すぐに脆弱性のスキャンが始まりました。

```text
$ aws ecr describe-image-scan-findings --repository-name uitho-checkin --image-id imageTag=$TAG \
    --query 'imageScanFindings.findingSeverityCounts'
{ "HIGH": 5, "MEDIUM": 6, "CRITICAL": 2 }
```

CRITICALの2件はベースイメージの`perl`、HIGHの5件は`perl`と`util-linux`でした。どちらもアプリは直接使っていない、OSのパッケージです。

### 失敗するデプロイを試す

存在しないタグ（`v3-typo`）でデプロイしました。`probe.py`（02章で作ったもの）で、0.5秒ごとに`/health`を呼び続けました。

```bash
terraform apply -var image_tag=v3-typo
```

```text
(service uitho-checkin) was unable to place a task. Reason: CannotPullContainerError:
pull image manifest has been retried 7 time(s): failed to resolve ref
111122223333.dkr.ecr.ap-northeast-1.amazonaws.com/uitho-checkin:v3-typo: ... not found.
```

| 経過 | できごと |
|---|---|
| 0秒 | `terraform apply`は4秒で終わる（サービスが落ち着くのを待たない） |
| 約2分ごと | 新しいタスクがイメージの取得に失敗する（7回試してから止まる） |
| 約11分（681秒） | 5つ目の失敗で、サーキットブレーカーが戻し始める |
| 約12分（742秒） | 前のタスク定義で`COMPLETED` |

このあいだ、`probe.py`は1,446回呼んで、失敗は0でした。`deployment_minimum_healthy_percent = 100`なので、新しいタスクが動くまで、古いタスクが動き続けたからです。

ただし、戻したあとで`terraform plan`をすると、Terraformはまだ`v3-typo`のタスク定義を使おうとしていました。

```text
  # aws_ecs_service.api will be updated in-place
Plan: 0 to add, 1 to change, 0 to destroy.
```

!!! question "考えてみよう　`CA01-CNTR-002-Q2`"

    サーキットブレーカーが戻してくれたのに、Terraformの状態は「壊れた版」のままでした。

    - このまま、だれかが別の目的で`terraform apply`すると、何が起きますか。
    - 失敗に早く気づき、Terraformとずれないようにするには、どうすればよいですか（`aws_ecs_service`の設定や、CI/CDの手順で考えてください）。

## Claudeと答え合わせしよう

```text
CA01-CNTR-002-H1
infra/ の Terraform を見て、実行ロールとタスクロールの権限が、多すぎたり足りなかったりしないか確かめてください。
```

!!! essential "ここが大事"

    - 実行ロールは「起動のため」、タスクロールは「アプリのため」。権限を混ぜない
    - 秘密は`secrets`で渡し、`environment`に書かない。値は状態ファイルにも残さない
    - サーキットブレーカーは、利用者を守るが、Terraformの状態とはずれる。気づく仕組みと一緒に使う
    - イメージスキャンの結果は、「どのパッケージか」「アプリが使うか」「直った版があるか」を見て判断する

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| タスクが`CannotPullContainerError`で止まる | タグを間違えていないか。ECRにそのタグがあるか。`docker push`を忘れていないか |
| タスクが`exec format error`で止まる | イメージのアーキテクチャ（arm64・amd64）と、`runtime_platform`の`cpu_architecture`が合っているか |
| `ResourceInitializationError`（秘密が取れない） | 実行ロールに、その秘密の`GetSecretValue`があるか。タスクから443番で外に出られるか |
| ターゲットが`unhealthy` | ヘルスチェックのパスが`/health`か。タスクのセキュリティグループが、ALBからの8080を許しているか |

## 片付け

```bash title="一般形"
aws secretsmanager list-secrets [--query '取り出す式']   # 秘密の一覧
```

```bash
terraform destroy -var image_tag=$TAG
aws ecr describe-repositories --query 'repositories[?starts_with(repositoryName,`uitho`)].repositoryName'
aws secretsmanager list-secrets --query 'SecretList[?starts_with(Name,`uitho`)].Name'
aws logs describe-log-groups --log-group-name-prefix /ecs/uitho --query 'logGroups[].logGroupName'
```

実際には31個が178秒で消えました。ECRは`force_delete = true`なので、イメージごと消えます。秘密は`recovery_window_in_days = 0`なので、すぐに消え、同じ名前で作り直せます。手元のDockerに残ったイメージも、`docker rmi`で消しておきましょう。

!!! next "次のレベル"

    次のレッスンでは、GitHub ActionsからOIDCで、両方のクラウドにビルドとデプロイを自動で行い、失敗したら戻す仕組みを作ります。
