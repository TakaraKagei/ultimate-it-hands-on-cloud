---
id: C01-CNTR-004
title: CI/CDで届ける：試験・両方のクラウドへのリリース・自動で戻す
level: クラウド
area: コンテナのAPI
required: true
time_min: 240
cost: 約12円／時間（02と03の環境を動かしているあいだ）。GitHub Actionsは無料枠の中
clouds: [aws, gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Security hardening for GitHub Actions（OpenID Connect）"
    url: "https://docs.github.com/en/actions/concepts/security/openid-connect"
  - title: "GitHub-hosted runners reference（arm64 runners）"
    url: "https://docs.github.com/en/actions/reference/runners/github-hosted-runners"
  - title: "Rollbacks, gradual rollouts, and traffic migration（Cloud Run）"
    url: "https://cloud.google.com/run/docs/rollouts-rollbacks-traffic-migration"
  - title: "Cloud Run IAM roles"
    url: "https://cloud.google.com/run/docs/reference/iam/roles"
  - title: "How the Amazon ECS deployment circuit breaker detects failures"
    url: "https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html"
  - title: "Granting a user permissions to pass a role to an AWS service"
    url: "https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_passrole.html"
---

# CI/CDで届ける：試験・両方のクラウドへのリリース・自動で戻す

## このページでできるようになること

- 試験に通ったコミットだけを、AWSとGoogle Cloudの両方へ自動で届けるワークフローを書ける
- リリース用の権限を、「そのリポジトリ・そのサービスだけ」に絞れる（`iam:PassRole`を含む）
- 失敗したリリースを見つけて戻す仕組みを作り、本当に戻ることを確かめられる
- CI/CDとTerraformが同じものを触るときの、受け持ちの分け方を説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `03-cntr/app/` | 01〜03で使ったアプリと`Dockerfile` |
| `03-cntr/04-cicd/repo/` | 自分で作る：練習用のリポジトリの中身（`app/`をコピーし、ワークフローを書く） |
| `03-cntr/04-cicd/repo/.github/workflows/release.yml` | 自分で作る（`C01-CNTR-004-H1`） |
| `03-cntr/04-cicd/oidc/aws/`・`oidc/gcp/` | 自分で作る（`C01-CNTR-004-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 02のCloud Runと03のECSを動かしているあいだ、1時間に約12円。GitHub Actionsは、無料のプランでも月2,000分まで無料（プライベートリポジトリ） |
| かかる時間 | 1回のリリースで約4分（ECSの入れ替えに約3分） |
| 必要なもの | 01章（`C01-WEB-005`）で作ったような、練習用のGitHubリポジトリ。02の`deploy.sh`と03の`infra/`で、両方の環境を作っておく |
| 気をつけること | 03の`infra/ecs.tf`に、下の「受け持ちを分ける」の設定を足してから作る |

## 案件の場面

!!! case "手で出すのをやめたい"

    **お客さま 久保さん：** 新しい版を出すたびに、真壁さんに頼んでいます。担当の2人だけで、安心して出せるようにしたいです。
    **先輩 真壁さん：** mainに入れたら、試験してから両方のクラウドに出す。失敗したら、利用者に影響が出る前に止めるか、すぐ戻す。そこまでを自動にしよう。

## まずイメージをつかもう

!!! analogy "例えると"

    CI/CDは、**お弁当工場の出荷ライン**です。
    - 試験のジョブは、出荷前の味見。味見で落ちたら、トラックに積まない
    - Cloud Runの`--no-traffic`は、お店の裏で店員だけが試食すること。よければ店頭に並べる
    - ECSの入れ替えは、棚の商品を1つずつ新しいものに替えること。新しいものがおかしければ、古いものを棚に戻す

    **例えが合わないところ：** 本物の工場では、出荷した商品は戻せません。ソフトウェアは、前の版がそのまま残っているので、すぐ戻せます。

```mermaid
flowchart LR
  P["main に push"] --> T["test<br>イメージを作り、中で動かす"]
  T --> G["gcp<br>amd64 → Artifact Registry"]
  T --> A["aws<br>arm64 → ECR"]
  G --> G1["--no-traffic で出す"] --> G2["タグの URL で試す"] --> G3["100% に切り替え"]
  A --> A1["タスク定義を登録"] --> A2["update-service"] --> A3["PRIMARY と<br>rolloutState を見る"]
  G3 -. "失敗" .-> GB["前のリビジョンへ"]
  A3 -. "失敗" .-> AB["前のタスク定義へ"]
```

## 仕組みを知ろう

### 1. ジョブを分ける

| ジョブ | すること | 権限 |
|---|---|---|
| `test` | イメージを作り、`STORE=memory`で動かし、`/health`とチェックインを試す。rootで動かないことも確かめる | `contents: read`だけ。クラウドにはログインしない |
| `gcp` | amd64のイメージを作って置く。トラフィックを流さずに出し、試してから切り替える | `id-token: write`（OIDC）と`contents: read` |
| `aws` | arm64の実行環境（`ubuntu-24.04-arm`）でイメージを作って置く。タスク定義を登録し、サービスを更新する | 同じ |

ワークフローの先頭は`permissions: {}`にして、要るジョブでだけ足します。`concurrency`で、リリースが同時に2つ走らないようにします。途中で止めると半端な状態が残るので、`cancel-in-progress: false`です。

### 2. リリース用の権限

**AWS**（`oidc/aws/oidc.tf`）

| 操作 | 範囲 |
|---|---|
| `ecr:PutImage`など、イメージを置く操作 | 03のリポジトリだけ |
| `ecs:RegisterTaskDefinition`・`ecs:DescribeTaskDefinition` | リソースを指定できない操作なので`*` |
| `ecs:UpdateService`・`ecs:DescribeServices` | 03のサービスだけ |
| `iam:PassRole` | 実行ロールとタスクロールだけ。`iam:PassedToService = ecs-tasks.amazonaws.com`のときだけ |
| `ecs:TagResource` | タスク定義を登録するとき（`ecs:CreateAction = RegisterTaskDefinition`）だけ |

`iam:PassRole`は、「このロールを、AWSのサービスに使わせてよい」という権限です。`*`にすると、タスク定義に管理者のロールを書いて登録し、コンテナの中から何でもできてしまいます。

**Google Cloud**（`oidc/gcp/wif.tf`）

| 役割 | 付ける先 |
|---|---|
| `roles/artifactregistry.writer` | 02のリポジトリだけ |
| `roles/run.developer` | 02のサービスだけ（`roles/run.admin`はIAMの設定まで変えられる） |
| `roles/iam.serviceAccountUser` | Cloud Run専用のサービスアカウントだけ |

新しいリビジョンは、02で作った専用のサービスアカウントで動きます。そのアカウントとして動かす権限（`actAs`）が要るので、そのアカウントにだけ`roles/iam.serviceAccountUser`を付けます。

### 3. 受け持ちを分ける

03で見たとおり、Terraformの外でタスク定義を替えると、次の`terraform plan`が元に戻そうとします。ここからは、**イメージの入れ替えはCI/CDが受け持つ**と決め、03の`aws_ecs_service`に次を足します。

```hcl
  lifecycle {
    ignore_changes = [task_definition]
  }
```

CPUやメモリなど、タスク定義そのものを変えるときは、Terraformで新しい版を作ってから、CI/CDで出し直します。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>CI/CD | 変更を自動で試し（CI）、自動で届ける（CD）仕組み |
| <span class="term-star">★</span>iam:PassRole | AWSのサービスに、あるロールを使わせる権限。渡せるロールを必ず絞る |
| ☆concurrency（GitHub Actions） | 同じグループのワークフローを、同時に1つだけ動かす設定 |
| ☆rolloutState（ECS） | デプロイの状態。`IN_PROGRESS`・`COMPLETED`・`FAILED` |

!!! question "考えてみよう　`C01-CNTR-004-Q1`"

    このワークフローは、AWSとGoogle Cloudに**別々に**届けます。片方だけ成功し、もう片方が失敗することがあります。

    - そのとき、利用者やお客さまにとって何が困りますか（R5を思い出してください）。
    - 「両方そろって成功したときだけ切り替える」には、ジョブの組み方をどう変えればよいですか。その代わりに失うものは何ですか。

## 自分で書いてみよう　`C01-CNTR-004-H2`

先に、リリース用の権限を作ります。

**作るファイル：** `03-cntr/04-cicd/oidc/aws/`と`oidc/gcp/`の12個

<!-- design:03-cntr/04-cicd/oidc -->
**`oidc/`の設計**

1. 01章の`C01-WEB-005`と同じく、信頼はリポジトリの番号と`main`だけ（AWSは`sub`を`StringEquals`、Google Cloudは`attribute_condition`）。
2. AWS：
    - 03で作ったものを`data`で探す（`aws_ecr_repository`、2つの`aws_iam_role`）
    - ロール`uitho-checkin-release`と、`data "aws_iam_policy_document" "release"`（上の表のとおり）
3. Google Cloud：
    - プールとプロバイダー
    - リポジトリに`google_artifact_registry_repository_iam_member`
    - サービスに`google_cloud_run_v2_service_iam_member`
    - サービスアカウントに`google_service_account_iam_member`
    - プロジェクト全体の役割（`google_project_iam_member`）は使わない
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-CNTR-004-H2
```

## 自分で書いてみよう　`C01-CNTR-004-H1`

**作るファイル：** `03-cntr/04-cicd/repo/.github/workflows/release.yml`

<!-- design:03-cntr/04-cicd/repo/.github/workflows/release.yml -->
**`release.yml`の設計**

1. `on.push.branches: [main]`、`paths`は`app/**`とこのファイル。`permissions: {}`、`concurrency`（`cancel-in-progress: false`）。
2. `env`：`TAG: ${{ github.sha }}`、`NAME: uitho-checkin`。
3. `test`：イメージを作り、`STORE=memory`で動かし、`/health`と`POST /checkins`（201）、rootでないことを試す。
4. `gcp`（`needs: test`）：
    - OIDCでログインし、`--platform linux/amd64`で作って置く
    - 今100%を受けているリビジョンを`PREV`に覚える（タグだけのものは`percent`がない）
    - `gcloud run deploy --no-traffic --tag candidate`、タグのURLで`/health`の版を確かめる
    - `update-traffic --to-revisions 新しいリビジョン=100`。切り替えた後で失敗したときだけ、`PREV`に戻す
5. `aws`（`needs: test`、`runs-on: ubuntu-24.04-arm`）：
    - ECRに置き、`describe-images`でそのタグがあることを確かめる
    - 今のタスク定義を`jq`で替えて（イメージと`APP_VERSION`）登録する。印のタグも付ける
    - `update-service`の後、`PRIMARY`のタスク定義と`rolloutState`を15秒ごとに見る
    - `PRIMARY`が前の版に替わったら（サーキットブレーカーが戻した）、失敗として扱う。失敗したら`PREV`に戻す
6. `actions/checkout`は`persist-credentials: false`。アクションは40文字のハッシュで固定。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py C01-CNTR-004-H1
```

`actionlint`（GitHub Actionsの書き方の検査）も通しておくと、シェルの書き間違いを見つけられます。

### 本物で確かめる

リポジトリの変数（Settings → Secrets and variables → Actions → Variables）を3つ作ります。`AWS_ROLE_ARN`・`GCP_WIF_PROVIDER`・`GCP_PROJECT_ID`です。それから`main`にpushします。

**1回目のリリース**

| ジョブ | かかった時間 |
|---|---|
| test | 29秒 |
| gcp | 1分35秒 |
| aws | 4分01秒（そのうち、ECSの入れ替えが約3分15秒） |

リリースのあとで03の`terraform plan`をすると、`ignore_changes`のおかげで「No changes」でした。

**失敗するリリース**

「営業時間の設定（環境変数`OPEN_HOURS`）がないと起動しない」変更を入れました。試験のジョブでは`OPEN_HOURS`を渡したので通りますが、クラウドには設定していません。その間、両方のURLを0.5秒ごとに呼び続けました。

| クラウド | 起きたこと |
|---|---|
| Google Cloud | 新しいリビジョンが起動に失敗し、`gcloud run deploy`が18秒でエラーになった。トラフィックは前のリビジョンのまま |
| AWS | 新しいタスクが起動してはすぐ止まった。約8分30秒後にサーキットブレーカーが前のタスク定義に戻し、ワークフローは`PRIMARY`の版が替わったことで失敗を見つけた |
| 利用者 | AWS 1,532回・Google Cloud 1,531回呼んで、**失敗は0回** |

```text
21:41:34 IN_PROGRESS arn:aws:ecs:ap-northeast-1:111122223333:task-definition/uitho-checkin:5
21:41:50 IN_PROGRESS arn:aws:ecs:ap-northeast-1:111122223333:task-definition/uitho-checkin:4
前のタスク定義に戻された
```

**試してみて直したこと（2つ）**

1. はじめは、Google Cloudでも失敗したら必ず`update-traffic`で前のリビジョンに戻していました。ところが、新しいリビジョンが壊れたままだと、この`update-traffic`も同じエラーで失敗しました。トラフィックは最初から動いていないので、戻す必要はありません。**切り替えた後の失敗だけ**戻すようにしました。
2. はじめは、リリースごとに`c-コミット`という名前のタグを付けていました。タグはリリースのたびに増え、トラフィックの一覧の先頭が「タグだけのリビジョン」になりました。`PREV`を正しく取れなくなるので、タグは`candidate`の1つに固定し、`percent == 100`のものを`PREV`にしました。

また、Google Cloudのコンソールでは、サービスが「失敗（Ready: False）」と赤く表示されたままでした。利用者には前のリビジョンが届いていて、問題はありません。直した版を出すと、元に戻りました。

**ほかのブランチからは、ログインできない**

`feature/try`ブランチから同じワークフローを動かすと、両方とも拒まれました。

```text
Could not assume role with OIDC: Not authorized to perform sts:AssumeRoleWithWebIdentity.
... response_message=The given credential is rejected by the attribute condition
```

!!! question "考えてみよう　`C01-CNTR-004-Q2`"

    AWSでは、失敗に気づくまで約8分30秒かかりました（Google Cloudは18秒）。

    - なぜAWSでは、こんなに時間がかかったのでしょうか。サーキットブレーカーが失敗とみなす条件を思い出してください。
    - もっと早く気づくには、ワークフローやサービスの設定をどう変えればよいですか。早くしすぎると、どんな困ることがありますか。

## Claudeと答え合わせしよう

```text
C01-CNTR-004-H1
release.yml を見て、失敗したのに成功に見えるところや、権限が強すぎるところがないか確かめてください。
```

!!! essential "ここが大事"

    - 試験に通ったものだけを届ける。権限は、届けるジョブにだけ、届け先のリソースにだけ付ける
    - 「待ったら落ち着いた」は「成功した」ではない。新しい版で落ち着いたかを確かめる
    - 戻す手順も、本物で失敗させて確かめる。試してはじめて見つかる間違いがある
    - CI/CDとTerraformが同じものを触るなら、どちらが何を受け持つかを決めて、設定に書く

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | `main`から動かしたか。`sub`の番号（所有者・リポジトリ）が合っているか |
| `rejected by the attribute condition` | `attribute_condition`の番号とブランチ。`GCP_WIF_PROVIDER`の値 |
| `iam:PassRole`の権限がないと言われる | タスク定義に書いたロールが、`PassRole`の`resources`に入っているか |
| Cloud Runのデプロイで`actAs`の権限がない | Cloud Run用のサービスアカウントに、`roles/iam.serviceAccountUser`を付けたか |
| `terraform plan`が、タスク定義を戻そうとする | `aws_ecs_service`に`ignore_changes = [task_definition]`を足したか |

## 片付け

```bash
terraform -chdir=oidc/aws destroy -var ...
terraform -chdir=oidc/gcp destroy -var ...
# 03 の infra を destroy し、02 の片付けを行う
aws ecs list-task-definitions --family-prefix uitho-checkin --status ACTIVE
```

CI/CDが登録したタスク定義は、Terraformの`destroy`では消えません。実際に、4つの版が残っていました。登録を外して（`deregister-task-definition`）から、消します（`delete-task-definitions`）。リポジトリの変数も消しておきましょう。

!!! next "次のレベル"

    03章はここまでです。04章では、サーバーを持たない作り（サーバーレス）で、申し込みが一度に集中する受付のシステムを作ります。
