---
id: CA01-START-003
title: 道具をそろえる
level: クラウド
area: クラウド特化の始め方
required: true
time_min: 120
cost: ほぼ0円（状態ファイルを置くバケット。数KBのファイルだけ）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Configuring IAM Identity Center authentication with the AWS CLI"
    url: "https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html"
  - title: "Backend Type: s3（Terraform）"
    url: "https://developer.hashicorp.com/terraform/language/backend/s3"
  - title: "Resource Groups Tagging API: GetResources"
    url: "https://docs.aws.amazon.com/resourcegroupstagging/latest/APIReference/API_GetResources.html"
  - title: "Use Claude Code with Chrome"
    url: "https://code.claude.com/docs/en/chrome"
---

# 道具をそろえる

## このページでできるようになること

- AWS CLIで、練習用の環境を、一時的な鍵で操作できるように設定できる
- Terraformの**状態ファイル**を、S3のバケットに安全に置ける
- 作るものすべてに印が付くように、Terraformを書ける
- 印を手がかりに、消し忘れをリージョンごとに探せる
- コンソールの操作で迷ったときに、Claude in Chromeに画面を見てもらう準備ができる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/00-start/03-tools/infra/` | 自分で作る（`CA01-START-003-H1`）：`versions.tf`・`backend.tf`・`providers.tf`・`main.tf` |
| `aws/00-start/03-tools/leftovers.sh` | 自分で作る（`CA01-START-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。状態ファイル（数KB）を置くバケットだけが残る。リソースグループは無料で、確かめたらすぐ消す |
| 必要な権限 | S3とResource Groupsを作れる人 |
| 使う道具 | AWS CLI v2、Terraform 1.10以上 |
| 残すもの | 状態ファイルのバケット1つ（クラウド編の間ずっと使う） |

## 案件の場面

!!! case "入社3日目　道具をそろえる"

    **先輩 真壁さん：** コンソールで作るのは分かりやすいけど、お客さまに納めるときは、同じものを何度でも作り直せるように、Terraformで書くのがうちの決まり。
    もう1つ大事なのが**状態ファイル**。Terraformが「何を作ったか」を覚えておくファイルで、これを自分のパソコンにだけ置くと、パソコンが壊れたら、作ったものを管理できなくなる。最初に、置き場所をクラウドに作っておこう。

!!! info "初級・中級の復習"

    中級の「[Terraformの状態ファイル](https://takarakagei.github.io/ultimate-it-hands-on-intermediate/intermediate/10-devops/03-terraform-state/)」で、stateの役目と、ロックの考え方を学びました。ここでは、それを本物のS3に置きます。

## まずイメージをつかもう

!!! analogy "例えると"

    状態ファイルは、**倉庫の在庫台帳**です。Terraformは、台帳と本物の棚を見比べて「足りないものを作る」「要らないものを消す」を決めます。

    - 台帳を自分の机にだけ置く：机がなくなると、何を作ったか分からなくなる
    - 台帳を共有の金庫（バケット）に置く：だれでも同じ台帳を見られる。古い版も残る（バージョニング）
    - ロック：2人が同時に台帳を書き換えないように、使っている間は鍵をかける

    **例えが合わないところ：** 本物の台帳と違い、状態ファイルには、パスワードなどの**秘密の値**がそのまま入ることがあります。だから、金庫は公開せず、暗号化します。

```mermaid
flowchart LR
  T["terraform plan / apply"] -->|"読む・書く<br>ロックする"| S[("状態ファイル<br>S3<br>非公開・暗号化・版を残す")]
  T -->|"作る・変える・消す<br>印を付ける"| R["クラウドのリソース<br>project=uitho-cloud"]
  L["leftovers.sh"] -->|"印で探す"| R
```

## 仕組みを知ろう

### 1. CLIは、一時的な鍵で使う

IAM Identity Centerを使っているなら、`aws configure sso`で「プロファイル」を作り、ログインのたびに一時的な鍵をもらいます。

```bash
aws configure sso                       # SSOの開始URL・リージョン・アカウント・役割を選ぶ。名前は uitho にする
aws sso login --profile uitho           # ブラウザでログインする（鍵は数時間で切れる）
export AWS_PROFILE=uitho                # このターミナルでは、uitho のプロファイルを使う
aws sts get-caller-identity
```

IAMユーザーのアクセスキーを使う場合は、キーをファイルやコードに書かず、`aws configure`の設定（`~/.aws/credentials`）だけに入れます。Terraformも、同じプロファイル（環境変数`AWS_PROFILE`）の鍵を使います。

### 2. 状態ファイルのバケットを作る

状態ファイルのバケットは、Terraformで作るものを管理する**前**に必要なので、CLIで作ります。

```bash
# 名前は世界で1つ。末尾を自分で変える
aws s3api create-bucket --bucket uitho-tfstate-xxxxxx --region ap-northeast-1 \
  --create-bucket-configuration LocationConstraint=ap-northeast-1
aws s3api put-bucket-versioning --bucket uitho-tfstate-xxxxxx --versioning-configuration Status=Enabled
aws s3api put-bucket-tagging --bucket uitho-tfstate-xxxxxx --tagging 'TagSet=[{Key=project,Value=uitho-cloud}]'
```

作ったバケットの設定を確かめた結果です。S3は、何も指定しなくても、公開をふさぐ設定と暗号化が最初から入っていました。

```text
# aws s3api get-public-access-block / get-bucket-encryption
"BlockPublicAcls": true, "IgnorePublicAcls": true,
"BlockPublicPolicy": true, "RestrictPublicBuckets": true
"SSEAlgorithm": "AES256"
```

### 3. Terraformのファイルを4つに分ける

| ファイル | 書くこと |
|---|---|
| `versions.tf` | Terraformとプロバイダーのバージョン |
| `backend.tf` | 状態ファイルの置き場所 |
| `providers.tf` | リージョン、全部に付ける印、変数 |
| `main.tf` | 作るもの |

- **バージョンの固定**：`version = "~> 6.0"`は「6.x なら上げてよい、7にはしない」の意味です。大きな番号が変わると、書き方も変わることがあります
- **ロック**：S3では`use_lockfile = true`で、S3の中にロック用のファイルを置きます。以前はDynamoDBの表でロックしていましたが、Terraformのドキュメントでは`dynamodb_table`は非推奨になっています
- **印を全部に付ける**：`provider "aws"`の`default_tags`に書くと、そのプロバイダーで作るすべてのリソースに付きます

### 4. 消し忘れを、印で探す

`aws resourcegroupstaggingapi get-resources`で、タグの付いたものを探せます。ただし、見えるのは**1つのリージョン**の中だけなので、リージョンごとに探します。どのリージョンにも属さないもの（予算、CloudFrontなど）は、`--region us-east-1`で出てきます。実際に、02で作った予算は、東京リージョンで探しても出ず、`us-east-1`で探すと出てきました。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>リモートの状態ファイル（Remote state） | Terraformの状態ファイルを、S3などの共有の場所に置くこと |
| <span class="term-star">★</span>状態のロック（State locking） | 2人が同時に`apply`して状態ファイルを壊さないように、使っている間は鍵をかけること |
| ☆AWS CLIのプロファイル（Profile） | AWS CLIの、アカウント・役割・リージョンの組。`AWS_PROFILE`で切り替える |
| ☆グローバルなリソース（Global resource） | どのリージョンにも属さないもの（予算・CloudFront・IAMなど）。探すときは`us-east-1`に出るものが多い |

!!! question "考えてみよう　`CA01-START-003-Q1`"

    チームの新人が、状態ファイル（`terraform.tfstate`）を、ほかのファイルと一緒にGitHubにpushしようとしています。

    - これが危ない理由を、2つ挙げてください（1つは「秘密」、もう1つは「チームで使うとき」の観点で）。
    - 状態ファイルのバケットを、Terraformの同じ`main.tf`の中で作らないのはなぜですか。

## 自分で書いてみよう　`CA01-START-003-H1`

状態ファイルをS3のバケットに置き、作るものすべてに印が付くTerraformを書きます。作るものは、費用のかからないリソースグループ1つにします。

```mermaid
flowchart LR
  AV["versions.tf<br>aws ~> 6.0"] --- AB["backend.tf<br>s3・ロック・暗号化"] --- AP["providers.tf<br>東京・default_tags"] --- AM["main.tf<br>リソースグループ"]
```

**作るファイル：** `aws/00-start/03-tools/infra/`の4つのファイル

<!-- design:aws/00-start/03-tools/infra -->
**`infra/`の設計**

1. `versions.tf`：`required_version = ">= 1.10"`。プロバイダーは`hashicorp/aws`の`"~> 6.0"`。
2. `backend.tf`：`backend "s3"`に`bucket`（自分のバケット）と`key`（`00-start/terraform.tfstate`）を書く。
    `region`・`encrypt = true`・`use_lockfile = true`も書く。
3. `providers.tf`：`region = "ap-northeast-1"`を書く。
    `default_tags`で、`project = "uitho-cloud"`と`lesson = "00-start"`を付ける。
4. `main.tf`：`aws_resourcegroups_group`で、タグ`project=uitho-cloud`の付いたものをまとめるグループを作る。
    `resource_query`の`query`は、`jsonencode`で書く。
5. どのファイルにも、アカウントIDを書かない。
<!-- /design -->

書けたら、まずファイルの中身を確かめます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-START-003-H1
```

合格したら、本物で作って、確かめて、消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/00-start/03-tools/infra
terraform init
terraform plan -out=tfplan      # 何が作られるかを読む
terraform apply tfplan
```

実際に実行した`plan`の一部です。`default_tags`に書いた印が、`tags_all`に入っています。

```text
  # aws_resourcegroups_group.uitho will be created
  + resource "aws_resourcegroups_group" "uitho" {
      + name     = "uitho-cloud"
      + region   = "ap-northeast-1"
      + tags_all = {
          + "lesson"  = "00-start"
          + "project" = "uitho-cloud"
        }
...
Plan: 1 to add, 0 to change, 0 to destroy.
```

`apply`のあと、バケットに状態ファイルができ、グループには印の付いたものが集まりました。

```text
$ aws s3 ls s3://uitho-tfstate-xxxxxx --recursive
00-start/terraform.tfstate
$ aws resource-groups list-group-resources --group uitho-cloud --query 'Resources[].Identifier.ResourceType' --output text
AWS::ResourceGroups::Group    AWS::S3::Bucket
```

グループの中に、グループ自身と、状態ファイルのバケット（CLIで印を付けたもの）が入っています。

## 自分で書いてみよう　`CA01-START-003-H2`

印を手がかりに、消し忘れを探すスクリプトを書きます。**探すだけで、消しません**。

**作るファイル：** `aws/00-start/03-tools/leftovers.sh`

<!-- design:aws/00-start/03-tools/leftovers.sh -->
**`leftovers.sh`の設計**

1. `aws resourcegroupstaggingapi get-resources`で、ARNの一覧を表示する。
    `--tag-filters Key=project,Values=uitho-cloud`で絞る。
    `--region`を`ap-northeast-1`と`us-east-1`の両方にして、2回探す（`for`で回してよい）。
2. 消すコマンドは入れない。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-START-003-H2
```

合格したら、`terraform destroy`で消し、本物で実行します。残るのは、状態ファイルのバケットと、02で作った予算だけのはずです。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/00-start/03-tools
(cd infra && terraform destroy)
./leftovers.sh
```

```text
== AWS（ap-northeast-1）：タグ project=uitho-cloud が付いたもの
arn:aws:s3:::uitho-tfstate-xxxxxx
== AWS（us-east-1）：タグ project=uitho-cloud が付いたもの
arn:aws:budgets::111122223333:budget/uitho-cloud-monthly
```

!!! warning "検索の結果には、少し遅れがある"

    タグで探した一覧は、消してすぐだと、まだ消えていないことがあります。02で見たように、ECSのクラスターは、消したあとも`INACTIVE`として、しばらく一覧に残りました。消したはずのものが出たら、そのサービスのコマンドで、本当に残っているかを確かめましょう。

## コンソールで迷ったら：Claude in Chrome

このコースのコンソールの手順は、文字で書いています。画面の表示はよく変わるので、「書いてあるボタンが見つからない」ときは、Claude CodeとChromeをつなぐと、Claudeに画面を見てもらいながら進められます。

1. Chrome（またはEdgeなどのChromium系のブラウザ）に、Chromeウェブストアから「Claude in Chrome」拡張機能（1.0.36以上）を入れる
2. Claude Codeを`claude --chrome`で起動する（起動中なら`/chrome`）
3. 「AWSのコンソールで、予算の画面を開いて、どこに金額を入れるか教えて」のように頼む

!!! warning "Claude in Chromeを使うときの注意"

    - AnthropicのPro・Max・Ultra・Team・Enterpriseのプランが必要です。APIキーでのログインや、Amazon Bedrockなどの経由では使えません。WSLでも使えません
    - Claudeは、あなたのブラウザのログイン状態を使います。クラウドへの**ログイン・MFA・支払いの情報の入力は、必ず自分で**行ってください。ログインの画面では、Claudeは止まってあなたに任せます
    - 「作成」「削除」などのボタンを押す前に、何をするのかを自分で読んで確かめましょう

## Claudeと答え合わせしよう

```text
CA01-START-003-H1
infra/ の Terraform と plan の結果を見て、チームで使うときに困るところがないか見てください。
```

!!! essential "ここが大事"

    - 状態ファイルは、非公開・暗号化・バージョニングのバケットに置き、ロックする
    - 状態ファイルのバケットは、Terraformで管理するものの外（先）に作る
    - `default_tags`で、作るものすべてに印を付ける
    - プロバイダーのバージョンは、大きな番号を固定する
    - 消し忘れは、印でリージョンごとに探す。探すスクリプトでは消さない

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `terraform init`で`AccessDenied`（S3） | `bucket`の名前と`region`。使っている人がそのバケットを読み書きできるか |
| `The SSO session associated with this profile has expired` | `aws sso login --profile uitho`で、もう一度ログインする |
| `Error acquiring the state lock` | ほかの`terraform`が動いていないか。止まったのが確かなら、表示されたIDで`terraform force-unlock` |

## 片付け

1. `infra/`で`terraform destroy`を実行する
2. `leftovers.sh`で、状態ファイルのバケットと予算だけが残っていることを確かめる
3. 状態ファイルのバケットは、クラウド編の間ずっと使うので**残す**（16章の最後で消す）

!!! next "次のレベル"

    これで、案件を進める準備ができました。次の01章では、みなと市の防災情報サイトの案件を、要件から組み立てます。
