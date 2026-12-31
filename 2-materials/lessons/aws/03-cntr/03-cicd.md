---
id: CA01-CNTR-003
title: CI/CDで届ける：試験・ECSへのリリース・自動で戻す
level: クラウド
area: コンテナのAPI
required: true
time_min: 240
cost: 約10円／時間（02の環境を動かしているあいだ）。GitHub Actionsは無料枠の中
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Security hardening for GitHub Actions（OpenID Connect）"
    url: "https://docs.github.com/en/actions/concepts/security/openid-connect"
  - title: "GitHub-hosted runners reference（arm64 runners）"
    url: "https://docs.github.com/en/actions/reference/runners/github-hosted-runners"
  - title: "How the Amazon ECS deployment circuit breaker detects failures"
    url: "https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-circuit-breaker.html"
  - title: "Granting a user permissions to pass a role to an AWS service"
    url: "https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_passrole.html"
---

# CI/CDで届ける：試験・ECSへのリリース・自動で戻す

## このページでできるようになること

- 試験に通ったコミットだけを、ECSへ自動で届けるワークフローを書ける
- リリース用の権限を、「そのリポジトリ・そのサービスだけ」に絞れる（`iam:PassRole`を含む）
- 失敗したリリースを見つけて戻す仕組みを作り、本当に戻ることを確かめられる
- CI/CDとTerraformが同じものを触るときの、受け持ちの分け方を説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/03-cntr/app/` | 01・02で使ったアプリと`Dockerfile` |
| `aws/03-cntr/03-cicd/repo/` | 自分で作る：練習用のリポジトリの中身（`app/`をコピーし、ワークフローを書く） |
| `aws/03-cntr/03-cicd/repo/.github/workflows/release.yml` | 自分で作る（`CA01-CNTR-003-H1`） |
| `aws/03-cntr/03-cicd/oidc/` | 自分で作る（`CA01-CNTR-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 02のECSを動かしているあいだ、1時間に約10円。GitHub Actionsは、無料のプランでも月2,000分まで無料（プライベートリポジトリ） |
| かかる時間 | 1回のリリースで約4分（ECSの入れ替えに約3分） |
| 必要なもの | 01章（`CA01-WEB-004`）で作ったような、練習用のGitHubリポジトリ。02の`infra/`で環境を作っておく |
| 気をつけること | 02の`infra/ecs.tf`に、下の「受け持ちを分ける」の設定を足してから作る |

!!! mydiagram "今回作るアーキテクチャ"

    03章の最初のレッスンで描いた自分の構成図（`aws/03-cntr/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の「開発者がイメージを置く」矢印が、CI/CD（試験・ビルド・リリース）に変わります
    - 図に、GitHub Actions と、失敗したら前の版に戻す流れを描き足そう

## 案件の場面

!!! case "手で出すのをやめたい"

    **お客さま 久保さん：** 新しい版を出すたびに、真壁さんに頼んでいます。担当の2人だけで、安心して出せるようにしたいです。
    **先輩 真壁さん：** mainに入れたら、試験してから出す。失敗したら、利用者に影響が出る前に止めるか、すぐ戻す。そこまでを自動にしよう。

## まずイメージをつかもう

!!! analogy "例えると"

    CI/CDは、**お弁当工場の出荷ライン**です。

    - 試験のジョブは、出荷前の味見。味見で落ちたら、トラックに積まない
    - ECSの入れ替えは、棚の商品を1つずつ新しいものに替えること。新しいものがおかしければ、古いものを棚に戻す

    **例えが合わないところ：** 本物の工場では、出荷した商品は戻せません。ソフトウェアは、前の版がそのまま残っているので、すぐ戻せます。

```mermaid
flowchart LR
  P["main に push"] --> T["test<br>イメージを作り、中で動かす"]
  T --> A["aws<br>arm64 → ECR"]
  A --> A1["タスク定義を登録"] --> A2["update-service"] --> A3["PRIMARY と<br>rolloutState を見る"]
  A3 -. "失敗" .-> AB["前のタスク定義へ"]
```

## 仕組みを知ろう

### 1. ジョブを分ける

| ジョブ | すること | 権限 |
|---|---|---|
| `test` | イメージを作り、`STORE=memory`で動かし、`/health`とチェックインを試す。rootで動かないことも確かめる | `contents: read`だけ。クラウドにはログインしない |
| `aws` | arm64の実行環境（`ubuntu-24.04-arm`）でイメージを作って置く。タスク定義を登録し、サービスを更新する | `id-token: write`（OIDC）と`contents: read` |

ワークフローの先頭は`permissions: {}`にして、要るジョブでだけ足します。`concurrency`で、リリースが同時に2つ走らないようにします。途中で止めると半端な状態が残るので、`cancel-in-progress: false`です。

### 2. リリース用の権限

`oidc/oidc.tf`に、次の権限だけを書きます。

| 操作 | 範囲 |
|---|---|
| `ecr:PutImage`など、イメージを置く操作 | 02のリポジトリだけ |
| `ecs:RegisterTaskDefinition`・`ecs:DescribeTaskDefinition` | リソースを指定できない操作なので`*` |
| `ecs:UpdateService`・`ecs:DescribeServices` | 02のサービスだけ |
| `iam:PassRole` | 実行ロールとタスクロールだけ。`iam:PassedToService = ecs-tasks.amazonaws.com`のときだけ |
| `ecs:TagResource` | タスク定義を登録するとき（`ecs:CreateAction = RegisterTaskDefinition`）だけ |

`iam:PassRole`は、「このロールを、AWSのサービスに使わせてよい」という権限です。`*`にすると、タスク定義に管理者のロールを書いて登録し、コンテナの中から何でもできてしまいます。

### 3. 受け持ちを分ける

02で見たとおり、Terraformの外でタスク定義を替えると、次の`terraform plan`が元に戻そうとします。ここからは、**イメージの入れ替えはCI/CDが受け持つ**と決め、02の`aws_ecs_service`に次を足します。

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

!!! question "考えてみよう　`CA01-CNTR-003-Q1`"

    ECSのローリング更新では、古いタスクと新しいタスクが、しばらく一緒に答えます。

    - その間に、利用者やお店のタブレットで、どんな困ることが起きえますか（例：画面とAPIの版がずれる、データの形が変わる）。
    - 困らないようにするには、アプリの変更の出し方をどう工夫すればよいですか。

## 自分で書いてみよう　`CA01-CNTR-003-H2`

先に、リリース用の権限を作ります。

**作るファイル：** `aws/03-cntr/03-cicd/oidc/`の6個

<!-- design:aws/03-cntr/03-cicd/oidc -->
**`oidc/`の設計**

1. 01章の`CA01-WEB-004`と同じく、信頼はリポジトリの番号と`main`だけ（`sub`を`StringEquals`）。
2. 02で作ったものを`data`で探す（`aws_ecr_repository`、2つの`aws_iam_role`）。
3. ロール`uitho-checkin-release`と、`data "aws_iam_policy_document" "release"`（上の表のとおり）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-CNTR-003-H2
```

## 自分で書いてみよう　`CA01-CNTR-003-H1`

**作るファイル：** `aws/03-cntr/03-cicd/repo/.github/workflows/release.yml`

<!-- design:aws/03-cntr/03-cicd/repo/.github/workflows/release.yml -->
**`release.yml`の設計**

1. `on.push.branches: [main]`、`paths`は`app/**`とこのファイル。`permissions: {}`、`concurrency`（`cancel-in-progress: false`）。
2. `env`：`TAG: ${{ github.sha }}`、`NAME: uitho-checkin`。
3. `test`：イメージを作り、`STORE=memory`で動かし、`/health`と`POST /checkins`（201）、rootでないことを試す。
4. `aws`（`needs: test`、`runs-on: ubuntu-24.04-arm`）：
    - ECRに置き、`describe-images`でそのタグがあることを確かめる
    - 今のタスク定義を`jq`で替えて（イメージと`APP_VERSION`）登録する。印のタグも付ける
    - `update-service`の後、`PRIMARY`のタスク定義と`rolloutState`を15秒ごとに見る
    - `PRIMARY`が前の版に替わったら（サーキットブレーカーが戻した）、失敗として扱う。失敗したら`PREV`に戻す
5. `actions/checkout`は`persist-credentials: false`。アクションは40文字のハッシュで固定。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-CNTR-003-H1
```

`actionlint`（GitHub Actionsの書き方の検査）も通しておくと、シェルの書き間違いを見つけられます。

### 本物で確かめる

リポジトリの変数（Settings → Secrets and variables → Actions → Variables）に`AWS_ROLE_ARN`を作ります。それから`main`にpushします。

**1回目のリリース**

| ジョブ | かかった時間 |
|---|---|
| test | 29秒 |
| aws | 4分01秒（そのうち、ECSの入れ替えが約3分15秒） |

リリースのあとで02の`terraform plan`をすると、`ignore_changes`のおかげで「No changes」でした。

**失敗するリリース**

「営業時間の設定（環境変数`OPEN_HOURS`）がないと起動しない」変更を入れました。試験のジョブでは`OPEN_HOURS`を渡したので通りますが、ECSには設定していません。その間、URLを0.5秒ごとに呼び続けました。

| 見たもの | 起きたこと |
|---|---|
| ECS | 新しいタスクが起動してはすぐ止まった。約8分30秒後にサーキットブレーカーが前のタスク定義に戻し、ワークフローは`PRIMARY`の版が替わったことで失敗を見つけた |
| 利用者 | 1,532回呼んで、**失敗は0回** |

```text
21:41:34 IN_PROGRESS arn:aws:ecs:ap-northeast-1:111122223333:task-definition/uitho-checkin:5
21:41:50 IN_PROGRESS arn:aws:ecs:ap-northeast-1:111122223333:task-definition/uitho-checkin:4
前のタスク定義に戻された
```

**ほかのブランチからは、ログインできない**

`feature/try`ブランチから同じワークフローを動かすと、拒まれました。

```text
Could not assume role with OIDC: Not authorized to perform sts:AssumeRoleWithWebIdentity.
```

!!! question "考えてみよう　`CA01-CNTR-003-Q2`"

    失敗に気づくまで約8分30秒かかりました。

    - なぜ、こんなに時間がかかったのでしょうか。サーキットブレーカーが失敗とみなす条件を思い出してください。
    - もっと早く気づくには、ワークフローやサービスの設定をどう変えればよいですか。早くしすぎると、どんな困ることがありますか。

## Claudeと答え合わせしよう

```text
CA01-CNTR-003-H1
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
| `iam:PassRole`の権限がないと言われる | タスク定義に書いたロールが、`PassRole`の`resources`に入っているか |
| `terraform plan`が、タスク定義を戻そうとする | `aws_ecs_service`に`ignore_changes = [task_definition]`を足したか |

## 片付け

```bash title="一般形"
aws ecs list-task-definitions --family-prefix 名前 --status ACTIVE   # タスク定義の版の一覧
```

```bash
terraform -chdir=oidc destroy -var ...
# 02 の infra を destroy する
aws ecs list-task-definitions --family-prefix uitho-checkin --status ACTIVE
```

CI/CDが登録したタスク定義は、Terraformの`destroy`では消えません。実際に、4つの版が残っていました。登録を外して（`deregister-task-definition`）から、消します（`delete-task-definitions`）。リポジトリの変数も消しておきましょう。

!!! next "次のレベル"

    03章はここまでです。04章では、サーバーを持たない作り（サーバーレス）で、申し込みが一度に集中する受付のシステムを作ります。
