---
id: CA01-TIER-003
title: Terraformで作る：ALB・Auto Scaling・RDS
level: クラウド
area: 3層のWebシステム
required: true
time_min: 240
cost: 約40円／時間（リージョナルNATが2ゾーン分、RDSのMulti-AZ、ALB、EC2が2台）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Password management with Amazon RDS and AWS Secrets Manager"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html"
  - title: "Using SSL/TLS to encrypt a connection to a DB instance（Amazon RDS）"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html"
  - title: "Configure the instance metadata options（IMDSv2）"
    url: "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html"
  - title: "Scheduled scaling for Amazon EC2 Auto Scaling"
    url: "https://docs.aws.amazon.com/autoscaling/ec2/userguide/ec2-auto-scaling-scheduled-scaling.html"
  - title: "Service-linked role for Amazon EC2 Auto Scaling"
    url: "https://docs.aws.amazon.com/autoscaling/ec2/userguide/autoscaling-service-linked-role.html"
  - title: "AWS Systems Manager Run Command"
    url: "https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command.html"
---

# Terraformで作る：ALB・Auto Scaling・RDS

## このページでできるようになること

- 3層の構成（ネットワーク・ロードバランサー・Auto Scaling・RDS）を、Terraformで組み立てられる
- パスワードを、コードや状態ファイルへ書かずにアプリへ渡せる
- SSHを使わずに、Session Manager（Run Command）でサーバーの中を調べられる
- 動かなかったときに、ログから原因を突き止めて直せる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/02-tier/app/app.py` | 最初からある（注文API。標準ライブラリとpsycopg2だけで動く） |
| `aws/02-tier/03-terraform/infra/` | 自分で作る（`CA01-TIER-003-H1`）：10個の`.tf`と`user_data.sh.tftpl` |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1時間で約40円。リージョナルNAT（2ゾーン分）0.124ドル、RDSのMulti-AZ 0.05ドル、ALB 0.024ドル、EC2 2台 0.022ドル、パブリックIPv4 |
| かかる時間 | `apply`に約15分（RDSのMulti-AZが約14分）。`destroy`に約5分 |
| 必要な権限 | 00章の練習用の権限。この中で、Auto Scalingのサービスにリンクされたロールが自動で作られることがある |
| 作るもの | 約40個のリソース |
| 気をつけること | **NATとRDSは、置いておくだけで時間の料金がかかる**。確かめたら、05の障害試験まで続けるか、すぐ`destroy`する |

!!! tip "05と続けて行うと安くすむ"

    05の障害試験は、このレッスンで作った環境をそのまま使います。同じ日に続けて行うと、作り直す時間と費用を節約できます。

!!! mydiagram "今回作るアーキテクチャ"

    02章の最初のレッスンで描いた自分の構成図（`aws/02-tier/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の全体（ALB・Auto Scaling・RDS）をコードで作ります
    - コードの`resource`と、図の図形が対応しているか見比べよう

## 案件の場面

!!! case "構築の日"

    **先輩 真壁さん：** 02で手で作ったネットワークに、NAT、ロードバランサー、Auto Scaling、RDSを足して、全部をTerraformにしよう。アプリは今のPythonのまま。パスワードは、だれの目にも触れないようにね。
    **あなた：** RDSにパスワードを作らせて、Secrets Managerに置いてもらいます。サーバーは起動するときに読みます。

## まずイメージをつかもう

!!! analogy "例えると"

    Auto Scalingグループと起動テンプレートは、<strong>レジ係の「採用の条件」と「人数の決まり」</strong>です。

    - 起動テンプレート：採用の条件（どの制服＝OS、どんな道具＝アプリ、どの社員証＝IAMロール）
    - Auto Scalingグループ：人数の決まり（最低2人、最大6人。具合の悪い人＝ヘルスチェックに落ちた人は、すぐ交代）

    **例えが合わないところ：** 交代したレジ係は、前の人の記憶を持っていません。サーバーには大事なデータを置かず、データベースに置きます。

```mermaid
flowchart LR
  U["利用者"] -->|"HTTP 80"| ALB["ALB<br>公開サブネット"]
  ALB -->|"8080<br>/health"| ASG["Auto Scaling グループ<br>アプリのサブネット ×2ゾーン"]
  ASG -->|"5432<br>TLS verify-full"| RDS[("RDS PostgreSQL<br>Multi-AZ")]
  ASG -->|"443"| NAT["リージョナルNAT"] --> SM["Secrets Manager<br>SSM"]
  ASG -.->|"S3（dnf）"| EP["ゲートウェイ型<br>エンドポイント"]
  RDS -. "パスワードを作って置く" .-> SM
```

## 仕組みを知ろう

### 1. パスワードをだれにも見せない

`aws_db_instance`に`manage_master_user_password = true`を書くと、RDSがパスワードを作り、Secrets Managerに置きます。Terraformのコードにも、状態ファイルにも残りません。サーバーは、起動するときに読みます。

```text
RDS が作る → Secrets Manager の秘密 → サーバーの IAM ロール（この秘密だけ読める）
           → user_data が読んで、root だけが読めるファイル（/etc/shop.env）に置く
           → systemd がそのファイルを環境変数としてアプリに渡す
```

RDSのドキュメントによると、この秘密は**既定で7日ごとに自動で変わります**（ローテーション）。起動のときに1回読むだけのアプリは、パスワードが変わったあと、新しい接続ができなくなります。これは05の考えてみようで扱います。

### 2. サーバーを守る3つの設定

| 設定 | 何を防ぐか |
|---|---|
| `key_name`を書かない・22番を開けない | SSHの鍵の流出。入るときはSession Manager（操作が記録される） |
| `http_tokens = "required"`（IMDSv2だけ） | サーバーの上のアプリをだまして、メタデータ（IAMロールの一時的な鍵）を盗む攻撃 |
| ディスクの暗号化、公開IPを付けない | ディスクの持ち出し、インターネットからの直接の接続 |

### 3. データベースへの接続を確かめる（verify-full）

暗号化するだけ（`sslmode=require`）では、つなぎ先が本物のRDSかを確かめません。`verify-full`にして、RDSの認証局の証明書（`global-bundle.pem`）で、証明書と接続先の名前を確かめます。

### 4. 夕方の山の前に台数を増やす

`aws_autoscaling_schedule`で、16:30（`time_zone = "Asia/Tokyo"`）に4台、20:30に2台へ戻します。予定で変えた台数を、次の`terraform apply`が元に戻さないように、Auto Scalingグループに`ignore_changes = [desired_capacity]`を書きます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>起動テンプレート（Launch template） | サーバーを作るときの設定（OS、種類、IAMロール、起動時のスクリプト）のひな形 |
| <span class="term-star">★</span>ヘルスチェック（Health check） | ロードバランサーが、サーバーが正しく答えるかを定期的に確かめる仕組み |
| ☆IMDSv2 | サーバーのメタデータを、トークンを使って安全に読む方式 |
| ☆サービスにリンクされたロール | AWSのサービスが、あなたの代わりに操作するための専用のロール。初めて使うときに自動で作られる |

!!! question "考えてみよう　`CA01-TIER-003-Q1`"

    `/health`は、データベースに`SELECT 1`ができるかまで確かめています。

    - この作りのよいところは何ですか。
    - データベースが30秒止まったとき、ALBとAuto Scalingは何をしますか。そのとき、困ることはありませんか（`health_check_type = "ELB"`であることに注意してください）。

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、ロードバランサー（ALB）・EC2（Auto Scaling）・RDSの3層の仕組みを作ります。

- `variables.tf`：ゾーンのリストや、台数の最小・最大などをまとめて受け取り、決まりに合うか確かめる
- `network.tf`：ゾーンごとに、公開・アプリ・データベースのサブネットを作る
- `database.tf`：RDSを作る。消すときに最後のスナップショットを残すかを決める
- `compute.tf`・`user_data.sh.tftpl`：起動テンプレートとAuto Scalingグループを作り、起動したときにアプリを置く

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 値の種類を決める：list・object・bool | `variables.tf`の`azs`・`asg`・`db_multi_az` |
| 2 | count：同じものを、数を決めて作る | `network.tf`で、サブネットをゾーンの数だけ作る |
| 3 | 条件式と null | `database.tf`で、削除保護のときだけ最後のスナップショットの名前を付ける |
| 4 | ファイルを読む：path.module・file・filebase64・templatefile | `compute.tf`の`user_data`で、アプリを埋め込んだ起動スクリプトを作る |
| 5 | lifecycle の ignore_changes：あとから変わる値を、元に戻さない | `compute.tf`のAuto Scalingグループの台数 |
| 6 | 書く順番と、STEPごとの確かめ | 設計のファイル全部 |

この設計では、新しい書き方を5つ使います。先に、手元で小さく試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/02-tier
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/try/02-tier
touch main.tf hello.tftpl app.py
```

### 1. 値の種類を決める：list・object・bool

**目的：** ゾーンは2つ以上のリスト、台数は最小・希望・最大の組、Multi-AZにするかは真か偽です。`variables.tf`は、それぞれに合った種類で受け取り、まちがった値を早めに止めます。

`variable`の`type`には、`string`・`number`のほかに、次の種類を書けます。

| `type` | 意味 | 値の例 |
|---|---|---|
| `bool` | `true`か`false` | `false` |
| `list(string)` | 文字列のリスト | `["ap-northeast-1a", "ap-northeast-1c"]` |
| `object({ min = number, max = number })` | 決まったキーを持つマップ | `{ min = 2, max = 6 }` |

`object`の値は、`var.asg.min`のように`.キー`で取り出します。

### 2. count：同じものを、数を決めて作る

**目的：** サブネットは、ゾーンごとに1つずつ、同じ形で作ります。ゾーンの数だけ書き並べずに、数を決めてくり返し作ります。

`count = 数`を書くと、同じリソースをその数だけ作ります。何番目かは`count.index`（0から）で分かります。作ったものは`種類.名前[番号]`で指し、`種類.名前[*].属性`と書くと、全部の属性のリストになります（`[*]`は「全部」）。

`cidrsubnet(範囲, 足すビット数, 番号)`は、大きなIPアドレスの範囲を、小さく区切った何番目かを返す関数です。`/16`に8ビット足すと`/24`になり、番号の分だけずれます。

```hcl title="一般形"
resource "種類" "名前" {
  count = 数                    # その数だけ作る
  引数  = count.index を使った式  # count.index は 0 から
}
# 指すとき：種類.名前[番号]　全部の属性のリスト：種類.名前[*].属性
```

`try/02-tier/main.tf`に、次のように書きます。`terraform_data`は、Terraformに最初からある、何も作らない練習用のリソースです（`input`に入れた値を覚えるだけ）。

```hcl title="aws/try/02-tier/main.tf"
variable "azs" {
  type    = list(string)
  default = ["ap-northeast-1a", "ap-northeast-1c"]
}

resource "terraform_data" "subnet" {
  count = length(var.azs)
  input = cidrsubnet("10.0.0.0/16", 8, count.index)
}
```

`length(リスト)`は、要素の数です。`terraform init`のあと`plan`すると、番号の付いた2つができることが分かります。

```text
$ terraform plan
Terraform will perform the following actions:

  # terraform_data.subnet[0] will be created
  + resource "terraform_data" "subnet" {
      + id     = (known after apply)
      + input  = "10.0.0.0/24"
      + output = (known after apply)
    }

  # terraform_data.subnet[1] will be created
  + resource "terraform_data" "subnet" {
      + id     = (known after apply)
      + input  = "10.0.1.0/24"
      + output = (known after apply)
    }

Plan: 2 to add, 0 to change, 0 to destroy.
```

```bash
terraform apply
```

`apply`（手元に状態ファイルを作るだけ）のあと、コンソールで確かめます。

```console
$ terraform console
> length(var.azs)
2
> cidrsubnet("10.0.0.0/16", 8, 1)
"10.0.1.0/24"
> cidrsubnet("10.0.0.0/16", 8, 10)
"10.0.10.0/24"
> terraform_data.subnet[0].output
"10.0.0.0/24"
> terraform_data.subnet[*].output
[
  "10.0.0.0/24",
  "10.0.1.0/24",
]
> exit
```

設計の「サブネット`app`は`10 + count.index`番から」は、`cidrsubnet(var.vpc_cidr, 8, 10 + count.index)`のように書きます。層ごとに番号の帯をずらすと、範囲が重なりません。

### 3. 条件式と null

**目的：** 削除保護をしているデータベースを消すときは、最後のスナップショットを残したいものです。削除保護をしていない練習のときは、残しません。条件で、名前を付けるか付けないかを切りかえます。

`条件 ? Aのとき : Bのとき`は、条件が`true`ならA、`false`ならBになる式です（Pythonの`A if 条件 else B`）。`null`は「書かなかったのと同じ」という特別な値です。

```console
$ terraform console
> true ? "uitho-final" : null
"uitho-final"
> false ? "uitho-final" : null
tostring(null)
> exit
```

`tostring(null)`は、「文字列の種類の`null`」という意味です。設計では、`deletion_protection`が`true`のときだけ最後のスナップショットの名前を付け、`false`のときは付けません。

### 4. ファイルを読む：path.module・file・filebase64・templatefile

**目的：** EC2を起動したときに動く`user_data`のスクリプトには、アプリのファイルと、データベースの場所などの値が要ります。別のファイルに書いたものを読んで、値を入れてから渡します。

| 書き方 | すること |
|---|---|
| `path.module` | この`.tf`があるフォルダ。ファイルの場所を、ここから書く |
| `file(パス)` | ファイルの中身を、文字列として読む |
| `filebase64(パス)` | ファイルの中身を、base64の文字列にする（どんなファイルも、1行の文字にできる） |
| `templatefile(パス, { 名前 = 値 })` | ファイルの中の`${名前}`を、値に置きかえた文字列にする |
| `base64encode(文字列)` | 文字列を、base64にする |

`hello.tftpl`と`app.py`に、次のように書いて試します。

```text title="aws/try/02-tier/hello.tftpl"
echo "こんにちは、${name}さん"
```

```text title="aws/try/02-tier/app.py"
print("hi")
```

```console
$ terraform console
> path.module
"."
> file("${path.module}/app.py")
<<EOT
print("hi")

EOT
> filebase64("${path.module}/app.py")
"cHJpbnQoImhpIikK"
> templatefile("${path.module}/hello.tftpl", { name = "佐藤" })
<<EOT
echo "こんにちは、佐藤さん"

EOT
> base64encode("hello")
"aGVsbG8="
> exit
```

`<<EOT`から`EOT`までは、何行もある文字列の表し方です。設計の`user_data`は、`templatefile`でスクリプトを作り、`base64encode`で起動テンプレートに渡します。アプリのファイルは`filebase64`で1行にして、テンプレートの中に埋め込みます。

### 5. lifecycle の ignore_changes：あとから変わる値を、元に戻さない

**目的：** Auto Scalingの台数は、混み具合に合わせて、AWSの側で変わります。次の`apply`で、Terraformがそれを元へ戻さないようにします。

`lifecycle { ignore_changes = [引数の名前] }`と書くと、その引数がクラウドの側で変わっても、Terraformは元に戻そうとしません。Auto Scalingの台数（`desired_capacity`）は、スケーリングのポリシーが変えます。書かないと、`apply`のたびに、Terraformが台数を元に戻してしまいます。

### 6. 書く順番と、STEPごとの確かめ

**目的：** ファイルが多いので、一度に書いてから確かめると、どこがまちがっているか探しにくくなります。少しずつ書いて、そのたびに確かめる順番を決めておきます。

ファイルが多いので、次の順に書き、STEPごとに`terraform validate`で確かめます。`alb.tf`（設計の8）を、`compute.tf`より先に書くと、どのSTEPでも`validate`が通ります。

1. **STEP 1**：`versions.tf`・`backend.tf`・`providers.tf`・`variables.tf`
2. **STEP 2**：`network.tf`・`security.tf`
3. **STEP 3**：`database.tf`
4. **STEP 4**：`alb.tf`
5. **STEP 5**：`compute.tf`・`user_data.sh.tftpl`
6. **STEP 6**：`outputs.tf`

## 自分で書いてみよう　`CA01-TIER-003-H1`

**作るファイル：** `aws/02-tier/03-terraform/infra/`の11個

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/aws/02-tier/03-terraform/infra
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/02-tier/03-terraform/infra
touch versions.tf backend.tf providers.tf variables.tf network.tf security.tf \
      database.tf compute.tf user_data.sh.tftpl alb.tf outputs.tf
```

<!-- design:aws/02-tier/03-terraform/infra -->
**`infra/`の設計**

1. `versions.tf`・`backend.tf`（`key = "02-tier/terraform.tfstate"`）・`providers.tf`：01章と同じ形。
2. `variables.tf`：
    - `name`・`vpc_cidr`・`azs`（2つ以上を`validation`で）・`instance_type`
    - `asg`（`min`・`desired`・`max`、min ≥ 2を`validation`で）と`peak_per_az`
    - `db_instance_class`・`db_multi_az`（既定true）・`deletion_protection`（既定false）
3. `network.tf`：
    - VPC、インターネットゲートウェイ
    - サブネット`public`・`app`・`db`（`count`でゾーンごと、`cidrsubnet`で番号の帯）
    - ルートテーブルは層ごと。`db`には道を書かない
    - リージョナルNAT（`availability_mode = "regional"`）と、S3のゲートウェイ型のエンドポイント
4. `security.tf`：
    - `aws_vpc_security_group_ingress_rule`・`egress_rule`で、1つずつ規則を書く
    - ALB←0.0.0.0/0:80、アプリ←ALB:8080、DB←アプリ:5432
    - アプリの出口は443とDBへの5432だけ
5. `database.tf`：サブネットグループと`aws_db_instance`。
    - PostgreSQL 17、`manage_master_user_password`、gp3、暗号化
    - `multi_az`・`publicly_accessible = false`・`backup_retention_period = 7`
    - バックアップと保守の時間は、日本時間の夜中
6. `compute.tf`：
    - AMIは、SSMのパラメーター（Amazon Linux 2023・arm64）から
    - IAMロール：`AmazonSSMManagedInstanceCore`と、`master_user_secret`の秘密だけを読むポリシー
    - 起動テンプレート：IMDSv2だけ、ディスクの暗号化、`templatefile`で`user_data`
    - Auto Scalingグループ：アプリのサブネット、`health_check_type = "ELB"`、`instance_refresh`、`ignore_changes`
    - スケーリング：`ALBRequestCountPerTarget`の目標追跡と、夕方の予定2つ
7. `user_data.sh.tftpl`：
    - `python3-psycopg2`を入れる。IMDSv2でインスタンスIDとゾーンを読む
    - アプリ（`filebase64`で埋め込む）とRDSの認証局の証明書を置く
    - Secrets Managerからパスワードを読み、`/etc/shop.env`（`umask 077`）へ
    - systemdのユニット（`User=shop`、`StateDirectory`、`ProtectSystem=strict`、`ProtectHome=true`）
8. `alb.tf`：
    - ALB（公開サブネット、`drop_invalid_header_fields`）
    - ターゲットグループ（`/health`、`deregistration_delay = 30`）とHTTPのリスナー
9. `outputs.tf`：`url`・`asg_name`・`db_identifier`・`target_group_arn`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-TIER-003-H1
```

合格したら、本物で作ります。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/02-tier/03-terraform/infra
terraform init -backend-config="bucket=自分の状態ファイルのバケット"
terraform apply
```

### 確かめる

実際に作って確かめた結果です（IDやアドレスは一部を伏せています）。ロードバランサーは、2つのゾーンのサーバーへ交互に振り分けました。

```text
$ for i in 1 2 3 4; do curl -s $URL/health; echo; done
{"status": "ok", "instance": "i-0xxxxxxxxxxxxxx13", "zone": "ap-northeast-1c"}
{"status": "ok", "instance": "i-0xxxxxxxxxxxxxx91", "zone": "ap-northeast-1a"}
{"status": "ok", "instance": "i-0xxxxxxxxxxxxxx91", "zone": "ap-northeast-1a"}
{"status": "ok", "instance": "i-0xxxxxxxxxxxxxx13", "zone": "ap-northeast-1c"}
$ curl -s -X POST $URL/api/orders -H 'Content-Type: application/json' -d '{"item":"牛乳","qty":2}'
{"id": 1, "instance": "i-0xxxxxxxxxxxxxx13", "zone": "ap-northeast-1c"}
$ curl -s -X POST $URL/api/orders -d '{"item":"卵","qty":0}'
{"error": "qty は 1〜99 にしてください"}
```

データベースは、インターネットから届きません。名前を引くと、VPCの中のアドレスが返ります。

```text
$ aws rds describe-db-instances --db-instance-identifier uitho-maruyama \
    --query 'DBInstances[0].[PubliclyAccessible,MultiAZ,AvailabilityZone,SecondaryAvailabilityZone,StorageEncrypted]'
False  True  ap-northeast-1c  ap-northeast-1a  True
$ dig +short uitho-maruyama.xxxxxxxxxxxx.ap-northeast-1.rds.amazonaws.com
10.20.21.219
$ nc -z -G 5 uitho-maruyama.xxxxxxxxxxxx.ap-northeast-1.rds.amazonaws.com 5432
（つながらない）
```

サーバーには公開IPがなく、IMDSv2だけを受け付けます。

```text
$ aws ec2 describe-instances --filters Name=tag:lesson,Values=02-tier Name=instance-state-name,Values=running \
    --query 'Reservations[].Instances[].[Placement.AvailabilityZone,PrivateIpAddress,PublicIpAddress,MetadataOptions.HttpTokens]'
ap-northeast-1a  10.20.10.209  None  required
ap-northeast-1c  10.20.11.105  None  required
```

## 動かなかったときの調べ方（実際に起きたこと）

この構成は、一度では動きませんでした。実際に起きた3つのつまずきと、調べ方です。

### 1. Auto Scalingグループが作れない

```text
Error: waiting for Auto Scaling Group (uitho-maruyama-app) capacity satisfied: ...
Failed: Access denied when attempting to assume role
arn:aws:iam::111122223333:role/aws-service-role/autoscaling.amazonaws.com/AWSServiceRoleForAutoScaling.
```

このアカウントで初めてAuto Scalingグループを作ったため、サービスにリンクされたロールが`apply`の途中に自動で作られていました（ロールの作成日時で確かめました）。作られた直後で、まだ使えなかったようです。もう一度`terraform apply`すると、作り直されて成功しました。

### 2. ヘルスチェックに通らない

ターゲットが`unhealthy`のままでした。SSHは使えないので、**Run Command**でサーバーの中のログを読みます。

```bash title="一般形"
aws ssm send-command --instance-ids サーバーのID --document-name AWS-RunShellScript --parameters 'commands=["コマンド"]'   # サーバーの中でコマンドを動かす
aws ssm get-command-invocation --command-id 命令のID --instance-id サーバーのID   # その結果を読む
```

```bash
aws ssm send-command --instance-ids i-xxxx --document-name AWS-RunShellScript \
  --parameters 'commands=["systemctl is-active shop","journalctl -u shop --no-pager -n 15"]'
aws ssm get-command-invocation --command-id <上の結果のID> --instance-id i-xxxx
```

```text
DB not ready (30/30): connection to server at "uitho-maruyama.xxxxxxxxxxxx...rds.amazonaws.com" (10.20.21.219),
port 5432 failed: could not open certificate file "/home/shop/.postgresql/postgresql.crt": Permission denied
```

PostgreSQLのライブラリは、利用者のホームディレクトリにある証明書のファイルを探します。systemdの`ProtectHome=true`が`/home`を見えなくしていたため、「読めない」というエラーになりました。利用者のホームを`/var/lib/shop`（`StateDirectory=shop`で作られる）に変えて直しました。ついでに、接続を`verify-full`にして、RDSの証明書まで確かめるようにしました。

### 3. 直したのに、古いアプリが動く

起動テンプレートの差分を見ると、埋め込んだアプリが古いものに戻っていました。`filebase64("${path.module}/../../app/app.py")`の相対パスが、別の場所の古いファイルを指していました。`terraform plan`の差分で`user_data`が変わるときは、中身を確かめましょう。

!!! question "考えてみよう　`CA01-TIER-003-Q2`"

    起動テンプレートを変えると、`instance_refresh`（`min_healthy_percentage = 50`）で、サーバーが少しずつ入れ替わります。実際に入れ替えているあいだ、0.5秒ごとに`/health`を呼び続けたところ、894回すべてが200でした（約9分）。

    - 入れ替えのあいだもエラーが出なかったのは、ALBのどの設定のおかげですか。
    - `min_healthy_percentage`を0にすると、何が起きますか。

## Claudeと答え合わせしよう

```text
CA01-TIER-003-H1
infra/ の Terraform を見て、要件（R1〜R9）やセキュリティの観点で足りない点を指摘してください。
```

!!! essential "ここが大事"

    - パスワードはRDSに作らせ、Secrets Managerから読む。コードにも状態ファイルにも置かない
    - SSHの鍵を使わず、Session Manager（Run Command）で調べる
    - 暗号化するだけでなく、つなぎ先が本物かまで確かめる（verify-full）
    - 動かなかったら、推測で直さず、ログで原因を確かめてから直す

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `AWSServiceRoleForAutoScaling`へのアクセスが拒否される | 初めて使うアカウントでは、ロールが作られた直後。少し待ってもう一度`apply` |
| ターゲットが`unhealthy`のまま | Run Commandで`journalctl -u shop`を読む。データベースへの接続、証明書、パスワード |
| `dnf install`が止まる | アプリのサブネットのルートテーブルに、NATへの道があるか。S3のエンドポイントがあるか |
| RDSの作成に時間がかかる | Multi-AZは約14分かかった。待つ |

## 片付け

05の障害試験を続けて行うなら、05のあとで片付けます。

```bash
terraform destroy
```

実際には約5分で消えました（RDSが3分24秒、NATが1分21秒）。消したあとで確かめます。

```bash title="一般形"
aws rds describe-db-instances [--query '取り出す式']   # データベースの一覧
aws ec2 describe-種類 [--filters Name=項目,Values=値] [--query '取り出す式']   # EC2 の部品（instances・nat-gateways など）の一覧
```

```bash
aws rds describe-db-instances --query 'DBInstances[?starts_with(DBInstanceIdentifier,`uitho`)].DBInstanceIdentifier'
aws ec2 describe-nat-gateways --filter Name=state,Values=available,pending --query 'length(NatGateways)'
aws ec2 describe-instances --filters Name=tag:project,Values=uitho-cloud Name=instance-state-name,Values=running \
  --query 'length(Reservations)'
```

`leftovers.sh`（タグの検索）には、消した直後のサーバーやディスクが、しばらく表示されることがあります。上のコマンドで、本当の状態を確かめましょう。

!!! next "次のレベル"

    次のレッスンでは、作った3層を、わざと壊します。インスタンスを止め、データベースを切り替え、スナップショットから戻して、本当に要件どおり続くかを確かめます。
