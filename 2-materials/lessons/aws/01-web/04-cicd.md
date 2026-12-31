---
id: CA01-WEB-004
title: GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）
level: クラウド
area: 静的サイトを世界に届ける
required: true
time_min: 180
cost: 03を作り直す分（ほぼ0円）。OIDCとIAMは無料
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Configuring OpenID Connect in Amazon Web Services（GitHub Docs）"
    url: "https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws"
  - title: "OpenID Connect reference（GitHub Docs）"
    url: "https://docs.github.com/en/actions/reference/security/oidc"
  - title: "Pay for file invalidation（Amazon CloudFront）"
    url: "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/PayingForInvalidation.html"
---

# GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）

## このページでできるようになること

- GitHub Actionsが、アクセスキーを持たずにAWSへログインする仕組み（OIDC）を説明できる
- 信頼の条件を、「このリポジトリのこのブランチだけ」に絞れる。名前ではなく番号で絞る理由を説明できる
- 配る作業に要る権限だけのロールを作り、ポリシーシミュレーターで確かめられる
- 壊れにくい配り方（CSSを先、HTMLをあと、無効化、同時実行の禁止）をワークフローに書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/01-web/site/` | 最初からある（GitHubのリポジトリにコピーする） |
| `aws/01-web/04-cicd/oidc/` | 自分で作る（`CA01-WEB-004-H1`）：信頼と権限のTerraform |
| `aws/01-web/04-cicd/site-repo/.github/workflows/deploy.yml` | 自分で作る（`CA01-WEB-004-H2`）：ワークフロー |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 03を作り直す分（ほぼ0円）。OIDCのプロバイダーとIAMロールは無料。CloudFrontの無効化は月1,000パスまで無料（`/*`は1パスと数える） |
| かかる時間 | 03の`apply`に約3分。ワークフロー1回は約1分（実際に動かしたとき、pushから更新まで54秒） |
| 必要な権限 | 03と同じ。加えて、GitHubで自分のリポジトリを作れること |
| 作るもの | 練習用の**非公開**リポジトリ1つ、AWSに3つ（OIDCプロバイダー、ロール、ポリシー） |
| 気をつけること | 信頼の条件を書き忘れると、**GitHubのだれのリポジトリからでも**あなたのクラウドに入れてしまう。チェックに合格してから`apply`する |

!!! mydiagram "今回作るアーキテクチャ"

    01で描いた自分の構成図（`aws/01-web/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の「職員がファイルを置く」矢印が、**GitHub Actions**からの配信に変わります
    - 図に、GitHub と、キーなしで入るための**IAMロール**（OIDC）を描き足そう。ロールに許すのは、どの矢印の分だけかも書きこもう

## 案件の場面

!!! case "危機管理課の高橋さんからの相談"

    **高橋さん：** 避難所の情報を直すたびに、業者さんにお願いして待つのはつらいです。私たちがGitHubでファイルを直したら、そのまま公開されるようにできませんか。
    **先輩 真壁さん：** できます。ただ、GitHubに「クラウドの鍵」を置くのはやめましょう。漏れたら、だれでもサイトを書き換えられます。鍵を置かずに、その場で短い通行証をもらう仕組みを使います。

## まずイメージをつかもう

!!! analogy "例えると"

    アクセスキーは「合鍵」です。一度渡すと、だれが持っていても開けられ、なくしても気づきにくい。
    OIDCは「受付で、社員証を見せて、その日だけの入館証をもらう」方法です。

    - 社員証：GitHubが、ワークフローを動かすたびに発行する身分証（OIDCのトークン）。「どのリポジトリの、どのブランチか」が書いてある
    - 受付：AWSのSTS（Security Token Service）。社員証の発行元（GitHub）と中身を確かめる
    - 入館証：1時間ほどで切れる、一時的な認証情報。できることは、ロールに書いた分だけ

    **例えが合わないところ：** 受付は人ではなく、あなたが書いた条件（信頼ポリシー、属性の条件）だけで判断します。条件がゆるければ、知らない人にも入館証を出してしまいます。

```mermaid
sequenceDiagram
  participant GH as GitHub Actions
  participant STS as AWS STS
  participant C as S3・CloudFront
  GH->>GH: OIDCトークンを発行<br>(sub = repo:所有者@番号/リポジトリ@番号:ref:refs/heads/main)
  GH->>STS: トークンを渡す
  STS->>STS: 発行元・aud・subを、信頼ポリシーで確かめる
  STS-->>GH: 1時間ほどの一時的な認証情報
  GH->>C: ファイルを置く・キャッシュを無効化
```

## 仕組みを知ろう

### 1. `sub`の形が変わった（2026年7月15日より後のリポジトリ）

GitHubのOIDCトークンの`sub`（だれのトークンか）は、以前は`repo:所有者/リポジトリ:ref:refs/heads/main`でした。GitHubのドキュメントによると、2026年7月15日より後に作ったリポジトリでは、**所有者とリポジトリの番号**が入る形になりました。

```text
以前：     repo:octo-org/octo-repo:ref:refs/heads/main
新しい形： repo:octo-org@123456/octo-repo@456789:ref:refs/heads/main
```

理由は「名前の取り直し」です。リポジトリやユーザーを消すと、同じ名前をほかの人が取れます。名前だけで信頼していると、その人のワークフローが入れてしまいます。番号は使い回されません。実際に作った練習用のリポジトリでも、新しい形でした。

### 2. 信頼ポリシーで`aud`と`sub`をぴったり決める

ロールの信頼ポリシーに、次の2つを`StringEquals`で書きます。

- `token.actions.githubusercontent.com:aud`が`sts.amazonaws.com`
- `token.actions.githubusercontent.com:sub`が、上の新しい形（このリポジトリの`main`だけ）

`StringLike`と`*`で`repo:所有者/*`のように書くと、すべてのリポジトリ・すべてのブランチから入れます。IAMのドキュメントも、`sub`を条件に入れるよう勧めています。

### 3. 権限は「配る作業」の分だけ

| 作業 | 要る権限 |
|---|---|
| ファイルを置く・消す | `s3:PutObject`・`s3:DeleteObject`（このバケットの中だけ） |
| 一覧 | `s3:ListBucket`（このバケットだけ） |
| キャッシュの無効化 | `cloudfront:CreateInvalidation`・`GetInvalidation`（このディストリビューションだけ） |

バケットを消す・バケットポリシーを変える・ディストリビューションの設定を変える権限は入れません。ロールにできることは、**ポリシーシミュレーター**（`aws iam simulate-principal-policy`）で、作る前に確かめられます。

### 4. 壊れにくい配り方

- **CSSや画像を先に、HTMLをあとに置く**：HTMLを先に置くと、新しいHTMLが、まだないCSSを指す時間ができる
- <strong>最後に<code>--delete</code></strong>：消したファイルを、バケットからも消す
- **無効化してから終わる**：`aws cloudfront wait invalidation-completed`で、終わるまで待つ
- **同時に走らせない**：`concurrency`で、2つの更新が重なって古いほうがあとから上書きするのを防ぐ。`cancel-in-progress: false`にして、途中で止めない
- **アクションはコミットのハッシュで固定**：`@v6`のようなタグは付け替えられる。固定しないと、他人のコードの変更がそのまま動く

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>OIDC（OpenID Connect） | 「だれか」を証明するトークンを発行・確かめるための標準の仕組み |
| ☆一時的な認証情報 | 期限（1時間など）が来ると使えなくなる鍵。漏れても被害が小さい |
| ☆OIDCプロバイダー（IAM） | AWSのアカウントに登録する「信頼してよいトークンの発行元」。GitHub用は1つのアカウントに1つ |
| ☆ポリシーシミュレーター | ロールやユーザーが、ある操作をできるかどうかを、実行せずに確かめる道具 |

!!! question "考えてみよう　`CA01-WEB-004-Q1`"

    信頼の条件を次のように書いたとします。それぞれ、だれが入れてしまいますか。どう直せばよいですか。

    1. `sub`を`StringLike`で`repo:minato-bousai/*`にした
    2. `sub`を`StringEquals`で`repo:minato-bousai/bousai-site:ref:refs/heads/main`（番号のない古い形）にした
    3. `sub`を書かず、`aud`だけにした

## 自分で書いてみよう　`CA01-WEB-004-H1`

**作るファイル：** `aws/01-web/04-cicd/oidc/`の6つの`.tf`

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/04-cicd/oidc
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/04-cicd/oidc
touch {versions,backend,providers,variables,oidc,outputs}.tf
```

<!-- design:aws/01-web/04-cicd/oidc -->
**`oidc/`の設計**

1. `versions.tf`・`providers.tf`：03と同じ形（`default_tags`）。`backend.tf`の`key`は`01-web/oidc-aws.tfstate`。
2. `variables.tf`：`github_owner`・`github_repo`・`github_owner_id`・`github_repo_id`・`branch`（既定`main`）。
    03の値を受け取る`site_bucket`・`distribution_id`。
3. `oidc.tf`：
    - `aws_iam_openid_connect_provider`：`url`は`https://token.actions.githubusercontent.com`
    - 同じプロバイダーの`client_id_list`は`["sts.amazonaws.com"]`
    - `locals`の`subject`：`repo:所有者@番号/リポジトリ@番号:ref:refs/heads/ブランチ`
    - 信頼ポリシー（`data "aws_iam_policy_document" "trust"`）：`sts:AssumeRoleWithWebIdentity`。`aud`と`sub`を`StringEquals`で
    - ロール（`max_session_duration = 3600`）と、配る作業だけのポリシー（`data ... "deploy"`）。アカウントIDは`data "aws_caller_identity"`から
4. `outputs.tf`：`role_arn`と`subject`。

<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-WEB-004-H1
```

## 自分で書いてみよう　`CA01-WEB-004-H2`

**作るファイル：** `aws/01-web/04-cicd/site-repo/.github/workflows/deploy.yml`

<!-- design:aws/01-web/04-cicd/site-repo/.github/workflows/deploy.yml -->
**`deploy.yml`の設計**

1. `on`：`main`への`push`（`site/**`とこのファイルが変わったとき）と、手動実行（`workflow_dispatch`）。
2. `permissions`：`contents: read`と`id-token: write`だけ。
3. `concurrency`：グループを1つにし、`cancel-in-progress: false`。
4. `deploy`のジョブ（`timeout-minutes: 10`）：
    - `actions/checkout`と`aws-actions/configure-aws-credentials`（`role-to-assume: ${{ vars.AWS_ROLE_ARN }}`）。どちらもコミットのハッシュで固定
    - `aws s3 sync`を3回：HTMLを除いて、HTMLだけ、最後に`--delete`
    - `aws cloudfront create-invalidation --paths "/*"`のあと、`wait invalidation-completed`
    - `curl -f`で、ページが200を返すか確かめる
<!-- /design -->

アクションのコミットのハッシュは、次のように調べます（タグがコミットを直接指している場合）。

```bash
gh api repos/aws-actions/configure-aws-credentials/git/ref/tags/v6.3.3 --jq .object.sha
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-WEB-004-H2
```

### 本物で動かす

1. 03を`apply`し直し、`terraform output`を控える。
2. GitHubに**非公開**のリポジトリを作り、番号を調べる。

    ```bash title="一般形"
    gh repo create リポジトリ名 --private        # 非公開のリポジトリを作る
    gh api APIのパス --jq '取り出す式'           # GitHub の API を呼んで、結果から取り出す
    ```

    ```bash
    gh repo create uitho-bousai-site --private
    gh api repos/自分の名前/uitho-bousai-site --jq '"\(.owner.id) \(.id)"'
    ```

3. `oidc/`を`init`・`apply`する（変数は`TF_VAR_...`で渡す）。
4. リポジトリ変数を入れる（秘密ではないので、Secretsではなく変数）。

    ```bash title="一般形"
    gh variable set 変数名 -R 持ち主/リポジトリ -b "値"   # GitHub Actions の変数を登録する
    ```

    ```bash
    R=自分の名前/uitho-bousai-site
    gh variable set AWS_ROLE_ARN -R $R -b "$(terraform -chdir=oidc output -raw role_arn)"
    # AWS_SITE_BUCKET・AWS_DISTRIBUTION_ID・AWS_SITE_DOMAIN も同じように入れる
    ```

5. `site/`と`.github/`をリポジトリに入れて`push`する。

### 確かめる

実際に動かした結果です（名前と番号は例の値に替えています）。`shelters.html`の「版1」を「版2」に直して`push`しました。

```text
== 前
更新：版1
run exit=0 total 54s
更新：版2
```

次に、`feature/test`ブランチから手動で動かしました。AWSは入館証を出さず、サイトは版2のままでした。

```text
Retry AssumeRole: attempt 1 of 12 failed: Could not assume role with OIDC:
Not authorized to perform sts:AssumeRoleWithWebIdentity.
```

AWSのロールにできることを、ポリシーシミュレーターで確かめました。

```text
$ aws iam simulate-principal-policy --policy-source-arn <ロールのARN> \
    --action-names s3:PutObject s3:DeleteBucket s3:PutBucketPolicy \
    --resource-arns arn:aws:s3:::uitho-minato-site-xxxxxx/index.html ...
s3:PutObject       allowed
s3:DeleteBucket    implicitDeny
s3:PutBucketPolicy implicitDeny
（ほかのバケットへの s3:PutObject → implicitDeny）
cloudfront:CreateInvalidation  allowed
cloudfront:UpdateDistribution  implicitDeny
```

!!! question "考えてみよう　`CA01-WEB-004-Q2`"

    高橋さんから「職員がまちがえて`main`に直接`push`したら、すぐ公開されてしまいますね」と言われました。

    - この心配を減らす方法を、GitHubの設定とワークフローの両方から2つ以上挙げてください。
    - そのとき、信頼ポリシーの`sub`は、どう変える必要がありますか（ヒント：GitHubの「環境（environment）」を使うと、`sub`の形が変わる）。

## Claudeと答え合わせしよう

```text
CA01-WEB-004-H1
oidc/ の Terraform を見て、信頼の条件と権限に、ゆるいところがないか指摘してください。
```

```text
CA01-WEB-004-H2
deploy.yml を見て、壊れやすいところや、権限の付けすぎがないか指摘してください。
```

!!! essential "ここが大事"

    - クラウドの鍵をGitHubに置かない。OIDCで、動くたびに短い認証情報をもらう
    - 信頼の条件は「このリポジトリ・このブランチ」にぴったり絞る。名前ではなく番号で
    - 権限は、配る作業の分だけ。シミュレーターや本物の失敗で確かめる
    - 配る順番（CSS→HTML→無効化）と、同時実行の禁止で、壊れた状態を見せない

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | `sub`の形（番号入りか）、ブランチ名、`permissions`に`id-token: write`があるか |
| `EntityAlreadyExists`（OIDCプロバイダー） | GitHubのOIDCプロバイダーはアカウントに1つ。ほかの用途ですでにあるなら、作らずに`data`で参照する |
| `AccessDenied`（`aws s3 sync`の途中） | `--delete`で消すための`s3:DeleteObject`と、一覧の`s3:ListBucket`（バケット自体のARN）があるか |

## 片付け

作った順の逆に消します。03の片付けは、03の手順どおりです。

```bash
terraform -chdir=oidc destroy
# 03 も destroy する（バージョニングしたバケットは、古い版を先に消す）
gh variable list -R $R                 # 変数を消す：gh variable delete 名前 -R $R
```

- 練習用のリポジトリは、GitHubの画面（Settings → Danger Zone）で消します。`gh repo delete`を使うには、`gh auth refresh -s delete_repo`で権限を足す必要があります。

!!! next "次のレベル"

    01章はここまでです。02章では、注文が集中する「ネットスーパー」を、VPC・ロードバランサー・Auto Scaling・データベースの3層で作ります。CDNだけでは足りない、サーバーとデータのある構成です。
