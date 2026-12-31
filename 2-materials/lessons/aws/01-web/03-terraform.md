---
id: CA01-WEB-003
title: Terraformで作る：ヘッダー・ログ・エラーページまで
level: クラウド
area: 静的サイトを世界に届ける
required: true
time_min: 180
cost: ほぼ0円（S3に数KB、ログ数KB。CloudFrontは無料枠の中）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Resource: aws_cloudfront_distribution（Terraform AWS Provider）"
    url: "https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/cloudfront_distribution"
  - title: "Configure standard logging (v2)（CloudFront）"
    url: "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/standard-logging.html"
  - title: "Logs sent to Amazon S3（CloudWatch Logs）"
    url: "https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AWS-logs-infrastructure-V2-S3.html"
  - title: "Restrict access to an Amazon S3 origin"
    url: "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html"
---

# Terraformで作る：ヘッダー・ログ・エラーページまで

## このページでできるようになること

- 02のコンソールで作った構成を、Terraformのコードにできる
- セキュリティヘッダー・エラーページ・アクセスの記録（標準ログv2）まで、コードで整えられる
- 1つの構成の中で、リージョンの違うプロバイダー（東京とus-east-1）を使い分けられる
- `plan`の差分なし、外からの確かめ、ログの到着まで確かめてから、納品できる状態と言える

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/01-web/site/` | 最初からある（`404.html`も入っている） |
| `aws/01-web/03-terraform/infra/` | 自分で作る（`CA01-WEB-003-H1`）：8つの`.tf` |
| `aws/01-web/02-console/verify.sh` | 02で作ったもの。ここでも使う |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。従量課金のCloudFront（無料枠の中）、S3に数KB、ログの配信と保存が数KB |
| かかる時間 | `apply`に約3分、`destroy`に約4分（実際に作ったときの時間） |
| 必要な権限 | S3・CloudFront・CloudWatch Logsのログ配信（us-east-1）を作れる人 |
| 作るもの | 19個のリソース（バケット2つ、ディストリビューション、OAC、ポリシー類、ログの配信） |
| 前提 | 00章で作った、状態ファイルのバケット |

!!! mydiagram "今回作るアーキテクチャ"

    01で描いた自分の構成図（`aws/01-web/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の全体をコードで作り直します。02で作らなかった**ログのバケット**も加わります
    - 図にログがなければ、描き足そう。コードの`resource`と、図の図形が1つずつ対応しているかも見比べよう

## 案件の場面

!!! case "設計レビューでの指摘"

    **先輩 真壁さん：** コンソールで作ったものを、うちのセキュリティのチェックリストで見たら、3つ足りなかった。
    1つめは、ブラウザに「このサイトはHTTPSだけ」「ほかのサイトに埋め込ませない」と伝えるセキュリティヘッダー。2つめは、R8の「だれがいつ見たかを90日残す」アクセスの記録。3つめは、ないページで出るAWSの403の画面。市民向けの案内に替えたい。
    全部Terraformで書いて、`plan`で差分がないところまで確かめよう。コンソールで作ったほうは消してね。

## まずイメージをつかもう

!!! analogy "例えると"

    Terraformのコードは、**家の設計図と工事の記録を兼ねたもの**です。

    - 設計図（`.tf`）を見れば、どこに何があるかが分かる。レビューもできる
    - 同じ設計図で、もう1軒（本番）を同じように建てられる
    - 工事の記録（状態ファイル）と本物を見比べて（`plan`）、勝手な改装を見つけられる

    **例えが合わないところ：** 家の工事は順番を人が決めますが、Terraformは参照（`aws_s3_bucket.site.arn`のような書き方）から、作る順番を自分で決めます。バケットポリシーがディストリビューションのARNを参照すると、ディストリビューションを先に作ります。

```mermaid
flowchart TB
  subgraph tokyo["東京（ap-northeast-1）"]
    S[("site バケット<br>非公開・版を残す")]
    L[("logs バケット<br>90日で消す")]
  end
  subgraph global["グローバル"]
    CF["CloudFront<br>OAC・キャッシュ・ヘッダー<br>403→404ページ"]
  end
  subgraph use1["us-east-1"]
    DS["ログ配信の<br>source / destination / delivery"]
  end
  CF -->|"OACで読む"| S
  CF -.->|"アクセスの記録"| DS
  DS -->|"JSONで書き込む"| L
```

## 仕組みを知ろう

### 1. ファイルの分け方

| ファイル | 書くこと |
|---|---|
| `versions.tf`・`backend.tf`・`providers.tf` | 00章と同じ土台。`providers.tf`に、us-east-1の別名のプロバイダーを足す |
| `variables.tf` | 名前の頭、HTMLのTTL（0〜300秒の`validation`付き）、記録を残す日数 |
| `s3.tf` | サイトのバケットと、OACのためのバケットポリシー |
| `cloudfront.tf` | OAC、キャッシュポリシー、セキュリティヘッダー、ディストリビューション |
| `logging.tf` | ログのバケット（期限付き）と、標準ログv2の配信 |
| `outputs.tf` | ドメイン名、ディストリビューションID、バケット名 |

### 2. セキュリティヘッダー

レスポンスヘッダーポリシーで、CloudFrontが返すすべての応答にヘッダーを足します。

| ヘッダー | 意味 |
|---|---|
| `Strict-Transport-Security` | 「このサイトには、これから1年HTTPSでだけつなぐ」とブラウザに覚えさせる |
| `X-Content-Type-Options: nosniff` | ブラウザに、ファイルの種類を勝手に推測させない |
| `X-Frame-Options: DENY` | ほかのサイトの中に埋め込ませない（なりすましの画面に使わせない） |
| `Content-Security-Policy` | 読み込んでよい場所を、自分のサイトだけに限る |

### 3. アクセスの記録（標準ログv2）

CloudFrontのドキュメントによると、CloudWatchのAPIで標準ログを設定するときは、届け先がどこでも**us-east-1**を指定します。そこで、`provider "aws"`をもう1つ、`alias = "us_east_1"`で用意し、ログ配信の3つのリソースに`provider = aws.us_east_1`を付けます。届け先は東京のバケットにし、ライフサイクルで90日たったら消します（R8）。

バケットポリシーがないと、AWSが自動でログ配信用のポリシーを作ります。Terraformで管理するときは、自動で書き換えられて`plan`に差分が出ないよう、同じ内容を自分で書いておきます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>セキュリティヘッダー（Security headers） | HSTSなど、ブラウザに安全な動きをさせるためのHTTPのレスポンスヘッダー |
| ☆レスポンスヘッダーポリシー（Response headers policy） | CloudFrontが、応答にヘッダーを足したり消したりする設定 |
| ☆プロバイダーの別名（Provider alias） | 同じプロバイダーを、別のリージョンなどの設定で、もう1つ使うための名前 |

!!! question "考えてみよう　`CA01-WEB-003-Q1`"

    サイトのバケットにはバージョニングを付け、`force_destroy`は付けませんでした。ログのバケットには`force_destroy = true`を付けました。

    - サイトのバケットに`force_destroy`を付けないのは、本番でどんな事故を防ぐためですか。
    - その代わり、練習の片付けで何が起きるでしょう（片付けの節で、実際に起きたことを確かめましょう）。

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`に8つの`.tf`ファイルを書き、静的サイトをS3とCloudFrontで公開する仕組みを、コードで作ります。

- `variables.tf`・`outputs.tf`：キャッシュの秒数などの値を受け取る／できたドメインなどを外へ出す
- `s3.tf`：サイトのファイルを置くバケットを作り、CloudFrontからだけ読めるようにする
- `cloudfront.tf`：世界中にサイトを配るディストリビューションを作る
- `logging.tf`：アクセスのログを置くバケットを作る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 変数の決まり（validation）と出力（output） | `variables.tf`で`html_ttl`を0〜300に限る。`outputs.tf`で`domain`などを出す |
| 2 | 文字列に、ほかのリソースの値を埋め込む | `s3.tf`で、バケットの名前の末尾に`random_id`を付ける |
| 3 | data：作らずに、読む・組み立てる | `s3.tf`のバケットポリシーと、`cloudfront.tf`のキャッシュポリシー |
| 4 | depends_on：参照がないときに、順番を決める | `s3.tf`で、公開をふさいでからバケットポリシーを付ける |
| 5 | 2つのプロバイダーで、同じ値を使う | `providers.tf`の東京とus-east-1のプロバイダー |
| 6 | 書く順番と、STEPごとの確かめ | 8つのファイル全部 |

この設計では、00章で試した書き方に加えて、新しい書き方を6つ使います。先に、手元で小さく試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/01-web
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/01-web
touch main.tf
```

### 1. 変数の決まり（validation）と、出力（output）

**目的：** `variables.tf`では、HTMLのキャッシュの秒数`html_ttl`を受け取ります。まちがって大きな値を渡すと、直したページがなかなか届かないので、0〜300秒の外なら止めます。`outputs.tf`では、できたサイトのドメインなどを、あとのコマンドで使えるように出します。

`variable`には、`type`（値の種類）と`description`（何の値か）を書きます。`validation`のブロックを入れると、値が決まりに合わないとき、`plan`の前に止められます。`condition`には「正しいとき`true`になる式」を書き、`error_message`には止めたときの文を書きます。`&&`は「かつ」です。

`output`は、作ったものの値を、外から取り出せるようにするブロックです。

```hcl title="一般形"
variable "名前" {
  type        = 種類
  description = "何の値か"
  default     = 値

  validation {
    condition     = 正しいときに true になる式
    error_message = "止めたときの文。"
  }
}

output "名前" {
  value = 外へ出す値            # terraform output 名前 で取り出す
}
```

```hcl title="aws/try/01-web/main.tf"
variable "html_ttl" {
  type        = number
  description = "HTML のキャッシュの秒数"
  default     = 60

  validation {
    condition     = var.html_ttl >= 0 && var.html_ttl <= 300
    error_message = "0〜300秒にしてください。"
  }
}

output "ttl" {
  value = var.html_ttl
}
```

`terraform init`のあと、`-var 名前=値`で、決まりに合わない値を渡してみます。

```text
$ terraform plan -var html_ttl=600
Error: Invalid value for variable

  on main.tf line 1:
   1: variable "html_ttl" {
    ├────────────────
    │ var.html_ttl is 600

0〜300秒にしてください。

This was checked by the validation rule at main.tf:6,3-13.
```

決まりに合う値なら、`apply`で出力が記録され、`terraform output`で取り出せます。この`apply`は、手元に状態ファイルを作るだけです。

```bash
terraform apply
```

```bash title="一般形"
terraform output [-raw] 出力の名前   # output の値を表示する（-raw は、引用符なしの値だけ）
```

```bash
terraform output -raw ttl
```

`-raw`は、`"`を付けずに値だけを出す指定です（`60`と表示されます）。シェルの変数へ入れるときに使います。

### 2. 文字列に、ほかのリソースの値を埋め込む

**目的：** S3のバケットの名前は、世界中でほかの人と重なってはいけません。`s3.tf`は、名前の末尾にランダムな文字を付けて、重ならないようにします。

00章で試した`"${ }"`には、ほかのリソースの値も入れられます。バケットの名前は世界で1つでないといけないので、`random_id`（ランダムな値を作るリソース。`byte_length = 3`なら16進数で6文字）を末尾に付けます。

```hcl
bucket = "${var.name}-site-${random_id.suffix.hex}"   # 例：uitho-minato-site-3fa9c1
```

### 3. data：作らずに、読む・組み立てる

**目的：** `s3.tf`のバケットポリシーには、自分のアカウントIDと、ポリシーのJSONが要ります。`cloudfront.tf`では、AWSが用意したキャッシュポリシーを使います。どれも、作るのではなく読んだり組み立てたりするだけなので、`data`のブロックで書きます。

`data "種類" "名前" { … }`は、クラウドに何も作らずに、情報を読んだり、値を組み立てたりするブロックです。値は`data.種類.名前.属性`で使います。

| 書き方 | すること |
|---|---|
| `data "aws_caller_identity" "current" {}` | 今使っているアカウントの情報を読む。`data.aws_caller_identity.current.account_id`でアカウントIDになる（ファイルにIDを書かずにすむ） |
| `data "aws_iam_policy_document" "site" { … }` | IAMのポリシーのJSONを、HCLで組み立てる。`data.aws_iam_policy_document.site.json`でJSONの文字列になる |
| `data "aws_cloudfront_cache_policy" "optimized" { name = "Managed-CachingOptimized" }` | AWSが用意したキャッシュポリシーを、名前で探す |

`aws_iam_policy_document`は、ブロックの書き方を、ポリシーのJSONに直します。次の左のHCLから、右のJSONができます（`plan`で確かめた形です）。

```hcl
data "aws_iam_policy_document" "read" {
  statement {
    actions   = ["s3:GetObject"]
    resources = ["arn:aws:s3:::uitho-example-site/*"]
    principals {
      type        = "Service"
      identifiers = ["cloudfront.amazonaws.com"]
    }
  }
}
```

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::uitho-example-site/*",
      "Principal": { "Service": "cloudfront.amazonaws.com" }
    }
  ]
}
```

`statement`の中に書く`condition`のブロックは、JSONの`"Condition"`になります。たとえば、次の2つは同じ意味です。

- Terraform：`test = "StringEquals"`、`variable = "AWS:SourceArn"`、`values = [...]`
- JSON：`{"StringEquals": {"AWS:SourceArn": [...]}}`

### 4. depends_on：参照がないときに、順番を決める

**目的：** `s3.tf`のバケットポリシーは、公開をふさぐ設定を参照していません。それでも、公開をふさいでから付けたいので、作る順番を自分で決めます。

Terraformは、参照（`aws_s3_bucket.site.id`など）から作る順番を決めます。参照がないのに順番が要るときは、`depends_on = [リソースの種類.名前]`で「これのあとに作る」と書きます。この設計では、公開をふさぐ設定ができてから、バケットポリシーを付けます（同じバケットの設定を同時に変えると、失敗することがあるためです）。

```hcl
depends_on = [aws_s3_bucket_public_access_block.site]
```

### 5. 2つのプロバイダーで、同じ値を使う

**目的：** CloudFrontの証明書などはus-east-1、バケットは東京に作るので、`providers.tf`に2つのプロバイダーを書きます。どちらにも同じタグを付けるので、タグを1か所にまとめます。

00章の`locals`を使うと、東京とus-east-1の2つのプロバイダーに、同じタグを書かずにすみます。

```hcl
locals {
  tags = { project = "uitho-cloud", lesson = "01-web" }
}

provider "aws" {
  region = "ap-northeast-1"
  default_tags { tags = local.tags }
}
```

`alias`を付けたプロバイダーを使うリソースには、`provider = aws.us_east_1`と書きます（`"`で囲みません）。

### 6. 書く順番と、STEPごとの確かめ

**目的：** 8つのファイルを一度に書いてから確かめると、どこがまちがっているか探しにくくなります。少しずつ書いて、そのたびに確かめる順番を決めておきます。

8つのファイルを、設計の順に書きます。STEPごとに、`terraform validate`で確かめます（00章のとおり、最初に`terraform init -backend=false`を1回）。

1. **STEP 1**：`versions.tf`・`backend.tf`・`providers.tf`・`variables.tf`
2. **STEP 2**：`s3.tf`。ディストリビューションはまだないので、`validate`は「`aws_cloudfront_distribution.site`がない」と言います（STEP 3で消えます）
3. **STEP 3**：`cloudfront.tf`
4. **STEP 4**：`logging.tf`・`outputs.tf`

## 自分で書いてみよう　`CA01-WEB-003-H1`

**作るファイル：** `aws/01-web/03-terraform/infra/`の8つの`.tf`

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/03-terraform/infra
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/03-terraform/infra
touch versions.tf backend.tf providers.tf variables.tf s3.tf cloudfront.tf logging.tf outputs.tf
```

<!-- design:aws/01-web/03-terraform/infra -->
**`infra/`の設計**

1. `versions.tf`：00章と同じ。バケット名を世界で1つにするため、`hashicorp/random`（`~> 3.0`）も足す。
2. `backend.tf`：`backend "s3"`に`key = "01-web/terraform.tfstate"`・`region`・`encrypt`・`use_lockfile`。`bucket`は書かず、`terraform init -backend-config="bucket=..."`で渡す。
3. `providers.tf`：東京のプロバイダーと、`alias = "us_east_1"`のプロバイダー。どちらにも`default_tags`（`project = "uitho-cloud"`）。
4. `variables.tf`：`name`（既定`uitho-minato`）、`html_ttl`（既定60。`validation`で0〜300）、`log_retention_days`（既定90）。
5. `s3.tf`：
    - `random_id`（3バイト）を使った名前の、サイトのバケット
    - 公開をふさぐ設定（4つすべて`true`）、`BucketOwnerEnforced`、バージョニング、暗号化
    - `aws_iam_policy_document`で、`cloudfront.amazonaws.com`に`s3:GetObject`だけを許す
    - 条件は、`AWS:SourceArn`がこのディストリビューションであること。これをバケットポリシーにする
6. `cloudfront.tf`：
    - OAC（`s3`・`always`・`sigv4`）
    - HTML用のキャッシュポリシー（`default_ttl = var.html_ttl`、`max_ttl = 300`、Cookie・ヘッダー・クエリはキーに入れない、gzipとbrotli）
    - `data "aws_cloudfront_cache_policy"`で`Managed-CachingOptimized`を引く
    - レスポンスヘッダーポリシー（HSTS 1年・サブドメインも、`nosniff`、`DENY`、Referrer-Policy、CSP）
    - ディストリビューション：`default_root_object`と、オリジン（`bucket_regional_domain_name`とOAC）
    - 既定のビヘイビア（HTML用）と、`/css/*`のビヘイビア（CachingOptimized）。どちらも`redirect-to-https`・`compress`・ヘッダーポリシー付き
    - `custom_error_response`で、403を404の`/404.html`にする（エラーのキャッシュは10秒）
    - 証明書は`cloudfront_default_certificate`
7. `logging.tf`：
    - ログのバケット（`force_destroy = true`、公開をふさぐ、`BucketOwnerEnforced`）。ライフサイクルで`log_retention_days`日に消す
    - バケットポリシーで、`delivery.logs.amazonaws.com`に`s3:PutObject`を許す
    - 条件は、`aws:SourceAccount`が自分（`data "aws_caller_identity"`）であること
    - もう1つの条件は、`aws:SourceArn`が`arn:aws:logs:us-east-1:<自分>:delivery-source:*`であること
    - ログの配信の3つのリソースを、`provider = aws.us_east_1`で作る
    - 3つは、`aws_cloudwatch_log_delivery_source`・`_destination`・`aws_cloudwatch_log_delivery`
    - `_source`の`log_type`は`ACCESS_LOGS`
    - `_destination`は、`output_format = "json"`で、届け先をログのバケットにする
8. `outputs.tf`：`domain`・`distribution_id`・`site_bucket`・`logs_bucket`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-WEB-003-H1
```

合格したら、本物で作ります。02でコンソールから作ったものは、先に消しておきましょう。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/01-web/03-terraform/infra
terraform init -backend-config="bucket=自分の状態ファイルのバケット"
terraform plan -out=tfplan
terraform apply tfplan
aws s3 sync ../../site "s3://$(terraform output -raw site_bucket)/" --delete
```

```text
Plan: 19 to add, 0 to change, 0 to destroy.
...
aws_cloudfront_distribution.site: Creation complete after 2m51s [id=EDFDVBD6EXAMPLE]
aws_cloudwatch_log_delivery.cloudfront: Creation complete after 2s
Apply complete! Resources: 19 added, 0 changed, 0 destroyed.
```

### 確かめる

```text
$ curl -sI https://d111111abcdef8.cloudfront.net/
HTTP/2 200
x-frame-options: DENY
referrer-policy: strict-origin-when-cross-origin
content-security-policy: default-src 'self'; frame-ancestors 'none'
x-content-type-options: nosniff
strict-transport-security: max-age=31536000; includeSubDomains
$ curl -s -D - https://d111111abcdef8.cloudfront.net/old/page.html
HTTP/2 404
x-cache: Error from cloudfront
...<h1>ページが見つかりません</h1>
$ terraform plan -detailed-exitcode
No changes. Your infrastructure matches the configuration.
```

02の`verify.sh`も5つともOKでした（`DOMAIN`と`BUCKET`は、`terraform output -raw`で取り出す）。アクセスの記録は、見てから約2.5分後に、ログのバケットに届きました（1行が1つのJSON。IPアドレスは例の値に替えています）。

```text
AWSLogs/111122223333/CloudFront/EDFDVBD6EXAMPLE.2026-12-22-16.c09989e4.gz
{"date": "2026-12-22", "time": "16:37:36", "x-edge-location": "KIX56-P5", "c-ip": "203.0.113.10",
 "cs-method": "GET", "cs-uri-stem": "/shelters.html", "sc-status": "301", "x-edge-result-type": "Redirect"}
```

急ぎの更新は、CLIで無効化します。

```bash title="一般形"
aws cloudfront create-invalidation --distribution-id 配信のID --paths "パス" "パス"   # CDN の古い控えを消す
```

```bash
aws cloudfront create-invalidation --distribution-id "$(terraform output -raw distribution_id)" --paths "/shelters.html" "/index.html"
```

!!! question "考えてみよう　`CA01-WEB-003-Q2`"

    アクセスの記録には、市民のIPアドレスが入っていました。

    - IPアドレスは、個人情報として扱うべきだと思いますか。R8（不正アクセスの調査）と、守ることの釣り合いをどう考えますか。
    - 記録のバケットを読める人を、だれにするべきですか。90日より長く残すと、どんな危険がありますか。

## Claudeと答え合わせしよう

```text
CA01-WEB-003-H1
infra/ の Terraform を、セキュリティと運用の観点でレビューしてください。
```

!!! essential "ここが大事"

    - コンソールで作ったものは、コードにしてレビューし、何度でも同じものを作れるようにする
    - セキュリティヘッダー・エラーページ・アクセスの記録まで整えて、はじめて納品できる
    - CloudFrontの標準ログv2の設定はus-east-1。プロバイダーの別名で使い分ける
    - `apply`のあと、`plan`の差分なし・外からの確かめ・ログの到着まで確かめる

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `validation`のエラー | `html_ttl`が0〜300の範囲か |
| ログが届かない | 数分待つ。ログのバケットポリシーの`aws:SourceArn`が`us-east-1`の`delivery-source`か |
| 2回目の`plan`で、バケットポリシーに差分が出る | ログのバケットのポリシーを、自分で書いているか（AWSの自動の書き換えと食い違っていないか） |
| `destroy`で`BucketNotEmpty` | バージョニングしたバケットは、古い版まで消さないと消せない（片付けを見よう） |

## 片付け

実際に`terraform destroy`をすると、ディストリビューションは消えましたが、サイトのバケットで止まりました。

```text
aws_cloudfront_distribution.site: Destruction complete after 3m21s
Error: deleting S3 Bucket (uitho-minato-site-xxxxxx): ... BucketNotEmpty: The bucket you tried
to delete is not empty. You must delete all versions in the bucket.
```

バージョニングしたバケットは、古い版も消してから消します。**消すバケットの名前を、よく確かめてから**実行しましょう。

```bash
B=$(terraform output -raw site_bucket)     # 自分の練習用のバケットか、目で確かめる
aws s3api list-object-versions --bucket "$B" --output json \
  --query '{Objects: Versions[].{Key:Key,VersionId:VersionId}}' > versions.json
aws s3api delete-objects --bucket "$B" --delete file://versions.json
terraform destroy
```

`versions.json`の`Objects`が`null`（古い版がない）のときは、`delete-objects`を飛ばします。最後に00章の`leftovers.sh`で、状態ファイルのバケットと予算だけが残っていることを確かめます。

!!! next "次のレベル"

    次のレッスンでは、GitHub Actionsから、アクセスキーを持たずに（OIDCで）サイトを更新できるようにします。
