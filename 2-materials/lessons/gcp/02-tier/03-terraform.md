---
id: CG01-TIER-003
title: Terraformで作る：MIG・Cloud SQL・ロードバランサー
level: クラウド
area: 3層のWebシステム
required: true
time_min: 240
cost: 1時間で約20円（Cloud SQLの高可用性構成、ロードバランサー、VM 2台、Cloud NAT）。Cloud SQLの作成に約13分かかる
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "About high availability（Cloud SQL for PostgreSQL）"
    url: "https://cloud.google.com/sql/docs/postgres/high-availability"
  - title: "Configure private services access（Cloud SQL）"
    url: "https://cloud.google.com/sql/docs/postgres/configure-private-services-access"
  - title: "Configure SSL/TLS certificates（Cloud SQL for PostgreSQL）"
    url: "https://cloud.google.com/sql/docs/postgres/configure-ssl-instance"
  - title: "Set up an application health check and autohealing（Compute Engine）"
    url: "https://cloud.google.com/compute/docs/instance-groups/autohealing-instances-in-migs"
  - title: "Use write-only arguments（Terraform）"
    url: "https://developer.hashicorp.com/terraform/language/manage-sensitive-data/write-only"
  - title: "Cloud SQL Service Level Agreement"
    url: "https://cloud.google.com/sql/sla"
---

# Terraformで作る：MIG・Cloud SQL・ロードバランサー

## このページでできるようになること

- 01で決めた3層の構成を、Google CloudのサービスでTerraformにできる
- パスワードを、Terraformの状態ファイルにも残さずに作って渡せる（書き込み専用の属性）
- 自動修復（オートヒーリング）とロードバランサーのヘルスチェックを、役割で分けて設計できる
- Google Cloudの部品（グローバルのVPC、MIG、プライベートサービスアクセス）の特徴を、設計に結びつけて説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/02-tier/app/app.py` | 最初からある（03と同じアプリ） |
| `gcp/02-tier/03-terraform/infra/` | 自分で作る（`CG01-TIER-003-H1`）：9個の`.tf`と`startup.sh` |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 1時間で約20円。Cloud SQL（db-f1-microの高可用性構成）が1時間0.0273ドル、グローバルのロードバランサーの転送ルールが0.025ドル、ほかにVM 2台・ディスク・Cloud NAT |
| かかる時間 | `apply`に約17分（Cloud SQLが約13分）。`destroy`に約12分（MIGが約7分） |
| 必要な権限 | 00章で作った練習用のプロジェクトのオーナー |
| 作るもの | 27個のリソース |
| 気をつけること | 使うAPI（Compute Engine、Cloud SQL Admin、Service Networking、Secret Manager）を、先に有効にする。Cloud SQLのインスタンス名は、消したあとしばらく使い直せないので、名前の後ろに乱数を付ける |

```bash
gcloud services enable compute.googleapis.com sqladmin.googleapis.com \
  servicenetworking.googleapis.com secretmanager.googleapis.com
```

!!! mydiagram "今回作るアーキテクチャ"

    02章の最初のレッスンで描いた自分の構成図（`gcp/02-tier/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の全体（MIG・Cloud SQL・ロードバランサー）をコードで作ります
    - コードの`resource`と、図の図形が対応しているか見比べよう

## 案件の場面

!!! case "ネットワークの次は全体を"

    **PM 小野寺さん：** まるやまスーパーの設計、OKが出たわ。親会社もGoogle Cloudを使っているから、運用もそろえやすいって。
    **先輩 真壁さん：** 02で手で作ったネットワークに、VM・データベース・ロードバランサーを足して、全体をTerraformで組もう。とくに、データベースへの道の作り方と、VMを自動で直す仕組みに気をつけよう。

## まずイメージをつかもう

| 役割 | 使う部品 | 特徴 |
|---|---|---|
| ネットワーク | VPC（グローバル）、サブネット（リージョンごと） | 1つのサブネットが、リージョンの全ゾーンにまたがる |
| 外への出口 | Cloud Router + Cloud NAT | リージョンの部品。VMに外部IPを付けずに外へ出る |
| VMの集まり | リージョンのマネージドインスタンスグループ（MIG）+ インスタンステンプレート | 3ゾーンに均等に置き、壊れたVMを作り直す |
| ロードバランサー | グローバル外部アプリケーションロードバランサー | 転送ルール・プロキシ・URLマップ・バックエンドサービス |
| データベース | Cloud SQLの高可用性構成（REGIONAL） | 別のゾーンに予備を置き、同期で写す |
| データベースへの道 | プライベートサービスアクセス（VPCピアリング） | Cloud SQLは、Googleが管理する別のVPCにある |
| パスワード | 書き込み専用の属性で作り、Secret Managerに置く | 状態ファイルに残さない |
| 中に入る | IAP経由のSSH（OS Login） | 鍵を配らない。外部IPも要らない |

```mermaid
flowchart LR
  U["利用者"] -->|"HTTP 80"| LB["グローバル外部<br>アプリケーションLB"]
  LB -->|"8080 /health<br>（深いヘルスチェック）"| MIG["リージョンMIG<br>asia-northeast1-b・c"]
  MIG -. "TCP 8080<br>（浅い：自動修復）" .- AH["自動修復"]
  MIG -->|"5432<br>verify-ca"| SQL[("Cloud SQL<br>REGIONAL<br>プライベートIPだけ")]
  MIG --> NAT["Cloud NAT"] --> PKG["パッケージ"]
  MIG -->|"限定公開の<br>Google アクセス"| SM["Secret Manager"]
```

## 仕組みを知ろう

### 1. Cloud SQLへのプライベートな道

Cloud SQLは、自分のVPCの中ではなく、Googleが管理するVPCに置かれます。2つのVPCを**VPCピアリング**でつなぐのが、プライベートサービスアクセスです。

1. `google_compute_global_address`（`purpose = "VPC_PEERING"`）で、Cloud SQLに使わせるアドレスの範囲を予約する
2. `google_service_networking_connection`で、その範囲を使ってピアリングを作る
3. Cloud SQLの`ip_configuration`で、`ipv4_enabled = false`（公開IPなし）と`private_network`を指定する

### 2. パスワードを状態ファイルに残さない

Cloud SQLのユーザーのパスワードは、自分で作って渡します。Terraformでパスワードを作ると、ふつうは状態ファイルに残ってしまいます。

Terraform 1.11からの**書き込み専用の属性**（`*_wo`）と、`ephemeral`のリソースを組み合わせると、残さずにすみます。

```hcl
ephemeral "random_password" "db" {     # apply のあいだだけ存在する
  length  = 32
  special = false
}

resource "google_sql_user" "app" {
  password_wo         = ephemeral.random_password.db.result   # 状態ファイルに保存されない
  password_wo_version = 1                                     # 変えるときは番号を上げる
}
```

同じ値を、`google_secret_manager_secret_version`の`secret_data_wo`にも渡し、サーバーはSecret Managerから読みます。作ったあとで状態ファイルを調べると、どちらの値も空でした。

```text
google_secret_manager_secret_version {'secret_data': None, 'secret_data_wo': None, 'secret_data_wo_version': '1'}
google_sql_user {'password': None, 'password_wo': None, 'password_wo_version': 1}
```

### 3. 証明書の確かめ方（verify-ca）

PostgreSQLの`sslmode`には、`verify-ca`（証明書の発行元）と`verify-full`（それに加えて接続先の名前）があります。Cloud SQLの既定の認証局（インスタンスごとの認証局）は、インスタンスごとに別です。Cloud SQLのドキュメントによると、この場合は認証局を確かめれば、相手のインスタンスまで確かめたことになります。名前での確かめ（`verify-full`）は、共有の認証局などを使う場合に勧められています。そこで`sslmode=verify-ca`にし、インスタンスの認証局の証明書（`server_ca_cert`）をメタデータで渡します。

### 4. 自動修復とロードバランサーのヘルスチェックを分ける

MIGの自動修復は、ヘルスチェックに落ちたVMを**作り直します**。ロードバランサーのヘルスチェックは、落ちたVMに**振り分けないだけ**です。同じ「データベースまで確かめる」ヘルスチェックを両方に使うと、どうなるでしょうか。これは、下の「確かめる」で実際に起きたことです。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>マネージドインスタンスグループ（MIG） | 同じテンプレートから作ったVMの集まり。台数を保ち、自動修復し、少しずつ入れ替える |
| <span class="term-star">★</span>自動修復（Autohealing） | ヘルスチェックに落ちたVMを、MIGが作り直す仕組み |
| ☆プライベートサービスアクセス | Googleが管理するサービス（Cloud SQLなど）に、VPCピアリングでプライベートにつなぐ仕組み |
| ☆書き込み専用の属性（Write-only argument） | Terraformが、値を使うが状態ファイルやプランに保存しない属性 |

!!! question "考えてみよう　`CG01-TIER-003-Q1`"

    db-f1-microは、Cloud SQLのドキュメントで「SLAの対象外。テストと開発のためのもの」とされています。

    - 練習でdb-f1-microを使ったのはなぜですか。本番のまるやまスーパーでは、どう提案しますか。
    - ゾーンの構成と高可用性構成の費用を比べるとき、気をつけることは何ですか（インスタンスの時間の料金だけを見てよいですか）。

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、ロードバランサー・VM（MIG）・Cloud SQLの3層の仕組みを作ります。

- `variables.tf`：台数の最小・最大などをまとめて受け取り、決まりに合うか確かめる
- `compute.tf`：VMのサービスアカウントと権限、インスタンステンプレート、MIGを作る
- `network.tf`・`database.tf`・`lb.tf`：ネットワーク・データベース・ロードバランサーを作る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 値の種類を決める：object | `variables.tf`の`mig`（`min`・`max`） |
| 2 | for_each と toset：同じものを、キーごとに作る | `compute.tf`で、VMのサービスアカウントに権限をいくつか付ける |
| 3 | ファイルを読む：path.module と file | `compute.tf`のインスタンステンプレートの`metadata` |
| 4 | 書く順番と、STEPごとの確かめ | 設計のファイル全部 |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/02-tier
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/02-tier
```

### 1. 値の種類を決める：object

**目的：** MIGの台数の最小と最大は、いつも組で使います。1つの変数`mig`にまとめて受け取り、「最小は2以上、最大より大きくない」を確かめます。

`variable`の`type`に`object({ min = number, max = number })`と書くと、「決まったキーを持つマップ」になります。値は`{ min = 2, max = 4 }`のように書き、`var.mig.min`のように`.キー`で取り出します。`validation`の`condition`でも、`var.mig.min >= 2 && var.mig.min <= var.mig.max`のように使えます。

### 2. for_each と toset：同じものを、キーごとに作る

**目的：** VMのサービスアカウントには、ログを書く・指標を書くなど、いくつかの役割を付けます。同じ形のリソースを、役割の名前ごとに作ります。

`for_each`を書くと、同じリソースを、マップか集合の**キー**ごとに作ります。中では、`each.key`（キー）と`each.value`（値）を使えます。リストは、`toset(リスト)`で**集合**（同じものを2つ持たない、順番のないまとまり）にしてから渡します。集合のときは、`each.key`と`each.value`は同じ値です。

```hcl title="一般形"
resource "種類" "名前" {
  for_each = マップか集合        # キーごとに作る
  引数     = each.key や each.value を使った式
}
# 指すとき：種類.名前["キー"]
```

設計では、サーバーのサービスアカウントに、2つの役割を付けます。`main.tf`に次のように書きます。`terraform_data`は、Terraformに最初からある、何も作らない練習用のリソースです（`input`に入れた値を覚えるだけ）。

```hcl title="gcp/try/02-tier/main.tf"
resource "terraform_data" "app_logs" {
  for_each = toset(["roles/logging.logWriter", "roles/monitoring.metricWriter"])
  input    = "サービスアカウントに ${each.value} を付ける"
}
```

`terraform init`のあと、`plan`で確かめます。作ったものは`種類.名前["キー"]`で指します。

```text
$ terraform plan
Terraform will perform the following actions:

  # terraform_data.app_logs["roles/logging.logWriter"] will be created
  + resource "terraform_data" "app_logs" {
      + id     = (known after apply)
      + input  = "サービスアカウントに roles/logging.logWriter を付ける"
      + output = (known after apply)
    }

  # terraform_data.app_logs["roles/monitoring.metricWriter"] will be created
  + resource "terraform_data" "app_logs" {
      + id     = (known after apply)
      + input  = "サービスアカウントに roles/monitoring.metricWriter を付ける"
      + output = (known after apply)
    }

Plan: 2 to add, 0 to change, 0 to destroy.
```

```console
$ terraform console
> toset(["b", "a", "b"])
toset([
  "a",
  "b",
])
> exit
```

### 3. ファイルを読む：path.module と file

**目的：** VMで動かすアプリと起動スクリプトは、別のファイルに書いておきます。`compute.tf`は、それを読んでインスタンステンプレートに入れます。

`path.module`は、この`.tf`があるフォルダです。`file(パス)`は、ファイルの中身を文字列として読みます。設計では、アプリと起動スクリプトを、インスタンステンプレートの`metadata`に入れます。

```text title="gcp/try/02-tier/app.py"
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
> exit
```

`<<EOT`から`EOT`までは、何行もある文字列の表し方です。

### 4. 書く順番と、STEPごとの確かめ

**目的：** ファイルが多いので、一度に書いてから確かめると、どこがまちがっているか探しにくくなります。少しずつ書いて、そのたびに確かめる順番を決めておきます。

ファイルが多いので、設計の順に書き、STEPごとに`terraform validate`で確かめます（01章のとおり、最初に`terraform init -backend=false`を1回）。

1. **STEP 1**：`versions.tf`・`backend.tf`・`providers.tf`・`variables.tf`
2. **STEP 2**：`network.tf`
3. **STEP 3**：`database.tf`
4. **STEP 4**：`compute.tf`・`startup.sh`
5. **STEP 5**：`lb.tf`
6. **STEP 6**：`outputs.tf`

## 自分で書いてみよう　`CG01-TIER-003-H1`

**作るファイル：** `gcp/02-tier/03-terraform/infra/`の10個

<!-- design:gcp/02-tier/03-terraform/infra -->
**`infra/`の設計**

1. `versions.tf`：`google`と`random`。Terraformは1.11以上（書き込み専用の属性のため）。
2. `backend.tf`（`gcs`、`prefix = "02-tier"`）と`providers.tf`（`default_labels`）。
3. `variables.tf`：`project_id`・`region`・`name`・`machine_type`・`mig`・`db_tier`・`db_availability`。
4. `network.tf`：
    - VPC（`auto_create_subnetworks = false`）、サブネット（`private_ip_google_access = true`）
    - Cloud RouterとCloud NAT
    - ファイアウォール：ヘルスチェックの範囲（35.191.0.0/16・130.211.0.0/22）から8080、IAPの範囲（35.235.240.0/20）から22。どちらもタグ`shop-app`だけ
    - プライベートサービスアクセス（アドレスの予約とピアリング。`deletion_policy = "REMOVE_PEERING"`）
5. `database.tf`：
    - Cloud SQL（PostgreSQL 17、`availability_type = "REGIONAL"`、公開IPなし、`ssl_mode = "ENCRYPTED_ONLY"`）
    - バックアップとポイントインタイムリカバリ、保守の時間
    - データベース`shop`、`ephemeral "random_password"`、Secret Managerの秘密と`secret_data_wo`、`google_sql_user`の`password_wo`
6. `compute.tf`：
    - VMのサービスアカウント。権限は、その秘密の`secretAccessor`と、ログ・指標の書き込みだけ
    - インスタンステンプレート：外部IPなし、Shielded VM、OS Login、メタデータでアプリ・認証局・接続先・秘密の名前・`startup.sh`
    - ヘルスチェック2つ：ロードバランサー用（HTTP `/health`）と自動修復用（TCP 8080）
    - リージョンのMIG（自動修復は浅いほう、入れ替えで台数を減らさない）とオートスケーラー
7. `startup.sh`：03の`user_data`と同じ働き。`gcloud secrets versions access`でパスワードを読み、`DB_SSLMODE=verify-ca`。
8. `lb.tf`：バックエンドサービス（`EXTERNAL_MANAGED`）、URLマップ、HTTPプロキシ、グローバルアドレス、転送ルール（80）。
9. `outputs.tf`：`url`・`db_instance`・`mig`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-TIER-003-H1
cd gcp/02-tier/03-terraform/infra
terraform init -backend-config="bucket=自分の状態ファイルのバケット"
terraform apply -var="project_id=自分のプロジェクトID"
```

### 確かめる

実際に作って確かめた結果です。作成は27個、約17分（Cloud SQLが12分52秒）でした。ロードバランサーは、作ってから数分のあいだ404や502を返し、その後200になりました。

```text
$ for i in 1 2 3 4; do curl -s $URL/health; echo; done
{"status": "ok", "instance": "uitho-maruyama-app-xxxx", "zone": "asia-northeast1-c"}
{"status": "ok", "instance": "uitho-maruyama-app-yyyy", "zone": "asia-northeast1-b"}
{"status": "ok", "instance": "uitho-maruyama-app-xxxx", "zone": "asia-northeast1-c"}
{"status": "ok", "instance": "uitho-maruyama-app-yyyy", "zone": "asia-northeast1-b"}
$ gcloud sql instances describe uitho-maruyama-xxxx \
    --format="yaml(settings.availabilityType,gceZone,secondaryGceZone,settings.ipConfiguration.ipv4Enabled,ipAddresses)"
gceZone: asia-northeast1-c
ipAddresses:
- ipAddress: 10.250.64.2
  type: PRIVATE
secondaryGceZone: asia-northeast1-b
settings:
  availabilityType: REGIONAL
  ipConfiguration:
    ipv4Enabled: false
```

VMにも外部IPはありません（`gcloud compute instances list`で、`NAT_IP`が空）。

### 実際に起きたこと：データベースの切り替えで、全台が作り直された

最初は、ロードバランサーと自動修復の**両方に**、データベースまで確かめるヘルスチェック（`/health`）を使っていました。この状態で、`probe.py`（05で作る）を動かしながら、Cloud SQLを切り替えました。

```bash title="一般形"
gcloud sql instances failover インスタンス名   # 予備のゾーンに切り替える
```

```bash
gcloud sql instances failover uitho-maruyama-xxxx
```

1回目は、切り替えが約25秒で終わり、大きな問題はありませんでした。2回目は、切り替えに3分15秒かかり、次のことが起きました。

| 時刻（UTC） | できごと |
|---|---|
| 19:41:02 | 切り替えが始まる。`/health`が全台で503になる |
| 19:41:41 | 自動修復が、**2台とも同時に**作り直し始める |
| 19:44:17 | Cloud SQLの切り替えが終わる。でもVMは作り直しの途中 |
| 19:49:44 | VMの起動が終わり、やっと200に戻る |

利用者から見て、**約8分40秒**止まりました。データベースが戻ってからも、5分以上止まっていたことになります。

自動修復には、プロセスが8080番で待っているかだけを確かめる、浅いヘルスチェック（TCP）を使うように直しました。そのうえで、もう一度切り替えました。

```text
呼んだ回数 184／失敗 12／成功率 93.48%
止まった区間 1 回／いちばん長い区間 16.6 秒
```

Cloud SQLの切り替えは28秒で、止まったのは16.6秒でした。VMは作り直されませんでした。

### VMを1台消したとき

VMを1台消すと、MIGが同じ名前のVMを作り直しました。消しているあいだも含めて、1,197回呼んで失敗は0でした。新しいVMが振り分けられるようになるまでは、約7分かかりました。記録を見ると、MIGが作り直しを決めてから、実際にVMを作り始めるまでに約6分ありました。起動スクリプトにかかったのは約12秒です。

!!! question "考えてみよう　`CG01-TIER-003-Q2`"

    今回、Cloud SQLの切り替えにかかった時間は、25秒・3分15秒・28秒と、ばらつきました。Cloud SQLのドキュメントには、切り替えのあと、接続できるようになるまで約60秒かかるとあります。

    - お客さまへの報告で、「切り替えは約30秒」と書いてよいですか。
    - 切り替えにかかる時間がばらつくことに備えて、アプリの側でできることを2つ挙げてください。

## Claudeと答え合わせしよう

```text
CG01-TIER-003-H1
infra/ の Terraform を見て、01の設計（design.yml）と比べて、守りが弱くなっているところを指摘してください。
```

!!! essential "ここが大事"

    - 同じ役割のサービスでも、つなぎ方（Cloud SQLはピアリング）や、パスワードの扱いが違う
    - 書き込み専用の属性と`ephemeral`で、秘密を状態ファイルに残さない
    - 「作り直す」仕組みには浅いヘルスチェック、「振り分けない」仕組みには深いヘルスチェック
    - 1回の測定で結論を出さない。ばらつきも報告する

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| Cloud SQLの作成で、ネットワークのエラーになる | `google_service_networking_connection`より後に作られるよう、`depends_on`があるか |
| ロードバランサーが404や502を返す | 作った直後は、数分かかる。MIGのVMが`HEALTHY`になっているか |
| VMがパッケージを入れられない | Cloud NATがあるか。サブネットの`private_ip_google_access`（Secret Managerを使うため） |
| `failover`で409が返る | 前の切り替えの直後。数分待つ |
| `destroy`で「Producer services ... are still using this connection」 | Cloud SQLを消した直後は、プライベートサービスアクセスの接続を消せない。`deletion_policy = "REMOVE_PEERING"`で、ピアリングだけを外す |
| 同じ名前でCloud SQLを作り直せない | 消したインスタンス名は、しばらく使えない。名前の乱数を変える |

## 片付け

```bash
terraform destroy -var="project_id=自分のプロジェクトID"
gcloud sql instances list
gcloud compute instances list --filter="labels.project=uitho-cloud"
gcloud compute addresses list --filter="name~uitho"
```

実際には、最初の`destroy`が、プライベートサービスアクセスの接続のところで止まりました。

```text
Error: Unable to remove Service Networking Connection, ... Failed to delete connection;
Producer services (e.g. CloudSQL, Cloud Memstore, etc.) are still using this connection.
```

Cloud SQLは1分31秒で消えていましたが、接続はまだ使われている扱いでした。そこで、`google_service_networking_connection`に`deletion_policy = "REMOVE_PEERING"`を足しました。もう一度`destroy`すると、ピアリングだけが外れて、VPCまで消えました。この設定は、Cloud SQLが消えたあとでだけ働きます。

Cloud SQLと、予約したアドレス（ロードバランサーのアドレス、ピアリングの範囲）が消えたかを確かめます。

!!! next "次のレベル"

    次のレッスンでは、作った3層をわざと壊します。アプリを固め、Cloud SQLを切り替え、時刻を指定して複製し、全台を入れ替えます。結果は、お客さまへの報告にまとめます。
