---
id: CG01-WEB-003
title: Terraformで作る：Cloud Storage・ロードバランサー・Cloud CDN
level: クラウド
area: 静的サイトを世界に届ける
required: true
time_min: 180
cost: 約4円／時間（転送ルール。作ってから消すまで1時間なら数円）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Set up a backend bucket（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/setting-up-cdn-with-bucket"
  - title: "Configure private bucket access（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/configure-private-bucket-access"
  - title: "Use TTL settings and overrides（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/using-ttl-overrides"
  - title: "VPC network pricing（Forwarding rules）"
    url: "https://cloud.google.com/vpc/network-pricing"
  - title: "Configure log buckets（Cloud Logging）"
    url: "https://cloud.google.com/logging/docs/buckets"
---

# Terraformで作る：Cloud Storage・ロードバランサー・Cloud CDN

## このページでできるようになること

- Cloud Storageを非公開のまま、Cloud CDNから配れる
- 外部アプリケーションロードバランサーの部品（転送ルール・プロキシ・URLマップ・バックエンドバケット）を説明できる
- 作りの決めごと（キャッシュの長さ、記録の期間、待っているだけの費用）を、要件に結びつけて説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/01-web/site/` | 最初からある |
| `gcp/01-web/03-terraform/infra/` | 自分で作る（`CG01-WEB-003-H1`）：8つの`.tf` |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | グローバル転送ルールが、5つまで合わせて0.025ドル／時間（約4円）。転送ルールに付けた静的IPアドレスは無料。Cloud Storageとログは数KB |
| かかる時間 | `apply`に約1分。`destroy`に約1分（実際に作ったときの時間） |
| 必要な権限 | 練習用プロジェクトの編集者。Compute EngineのAPIを有効にする |
| 作るもの | 16個のリソース（バケット、ロードバランサーの部品、自己署名の証明書、ログバケットとシンク） |
| 気をつけること | **転送ルールは、置いておくだけで時間の料金がかかる**。確かめたら、その日のうちに消す |

!!! mydiagram "今回作るアーキテクチャ"

    01で描いた自分の構成図（`gcp/01-web/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の全体をコードで作り直します。02で作らなかった**ログバケット**と、そこへ送る仕組み（シンク）も加わります
    - 図にログがなければ、描き足そう。コードの`resource`と、図の図形の対応も見比べよう

## 案件の場面

!!! case "情報政策課の佐伯さんからの質問"

    **佐伯さん：** コンソールで作ったものは、本番でも同じように作れますか？ 担当が替わっても、同じものを作り直せるようにしてほしいです。
    **先輩 真壁さん：** 02で作った部品は10個近くありました。画面の手順を繰り返すと、抜けが出ます。Terraformにして、セキュリティヘッダーや404のページ、記録の期間まで、コードで決めよう。

## まずイメージをつかもう

!!! analogy "例えると"

    Google CloudのCDNは、**自分で組み立てる配送センター**です。部品を1つずつ置いて、つなぎます。

    - 転送ルール：センターの住所と受付の窓口（IPアドレスとポート443・80）
    - プロキシ：窓口で、荷物の封を開ける係（HTTPSの証明書）
    - URLマップ：行き先の仕分け表（どのパスを、どの棚へ）
    - バックエンドバケット：倉庫の棚（Cloud Storage）。Cloud CDNを付けると、全国に写しを置ける

    **例えが合わないところ：** 部品は多いですが、どれも設定だけで、サーバーはありません。組み立てるのは「流れ」で、建物ではありません。

```mermaid
flowchart LR
  U["市民"] -->|"443"| FR1["転送ルール<br>HTTPS"]
  U -->|"80"| FR2["転送ルール<br>HTTP"]
  FR2 --> P2["HTTPプロキシ"] --> M2["URLマップ<br>HTTPSへ301"]
  FR1 --> P1["HTTPSプロキシ<br>証明書"] --> M1["URLマップ"] --> BB["バックエンドバケット<br>Cloud CDN・ヘッダー"]
  BB -->|"https-lbの<br>サービスアカウント"| GCS[("Cloud Storage<br>非公開")]
```

## 仕組みを知ろう

### 1. 非公開のバケットを、CDNだけに読ませる

Cloud CDNのドキュメントには、バケットを公開する（`allUsers`に読み取りを許す）手順と、非公開のまま読ませる手順の両方があります。非公開にするには、`service-<プロジェクト番号>@https-lb.iam.gserviceaccount.com`に、読み取りの役割（Storage Object Viewer）だけを渡します。このサービスアカウントは、プロジェクトに最初のバックエンドバケットを作ったあとで使えるようになります。

### 2. キャッシュの決まりは、バックエンドバケットに1つ

非公開のバケットから返る応答には、キャッシュしない印が付いています。実際の記録でも、`RESPONSE_CACHE_CONTROL_NO_CACHE`と出ていました。そこで、`cache_mode`を`FORCE_CACHE_ALL`（すべてキャッシュ）にします。

TTLのドキュメントによると、`FORCE_CACHE_ALL`では、最大TTLは使われず、デフォルトTTLがすべてのファイルに効きます。実際、`max_ttl = 300`と書くと、`plan`のたびに「0から300に変える」という差分が出続けました。このため、この作りでは、CSSも60秒のキャッシュになります。

### 3. 記録は、何もしなくても残る（ただし30日）

ロードバランサーの記録は、Cloud Loggingに自動で入りました。ただ、ふつうの置き場所（`_Default`）は30日で消えます。R8の90日のために、保存期間90日の**ログバケット**を作り、**シンク**でこのサイトの記録だけを送ります。

要件ごとの作り方を、表にまとめます。

| 要件 | このレッスンの作り方 |
|---|---|
| 配信元を非公開に | `https-lb`のサービスアカウントにIAM（バケットは公開しない） |
| HTTPをHTTPSへ | HTTP用のURLマップで301 |
| パスごとのTTL | 1つのバックエンドバケットに1つ（分けるならバケットを分ける） |
| ないページ | `not_found_page`で404のページ |
| アクセスの記録 | 自動でCloud Logging → シンク → 90日のログバケット |
| 待っているだけの費用 | 転送ルールが時間で約4円（月に約2,800円） |

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ロードバランサー（Load balancer） | 入口で受けたリクエストを、後ろの置き場所や複数のサーバーに振り分ける仕組み |
| ☆バックエンドバケット（Backend bucket） | Google Cloudのロードバランサーの後ろに、Cloud Storageのバケットをつなぐ設定 |
| ☆転送ルール（Forwarding rule） | IPアドレスとポートで受けたリクエストを、プロキシに渡す設定。時間で料金がかかる |
| ☆ログバケットとシンク（Log bucket / Sink） | Cloud Loggingの記録の置き場所と、記録を選んで送る決まり |

!!! question "考えてみよう　`CG01-WEB-003-Q1`"

    この作りでは、CSSも60秒しかキャッシュされません。

    - これで困るのは、どんな場面ですか。費用と速さの両方で考えてください。
    - CSSを長くキャッシュするには、どんな構成にすればよいですか（URLマップとバックエンドバケットを使って考えてください）。

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`に8つの`.tf`ファイルを書き、静的サイトをCloud StorageとCDN付きのロードバランサーで公開する仕組みを、コードで作ります。

- `variables.tf`・`outputs.tf`：キャッシュの秒数などの値を受け取る／できたIPアドレスなどを外へ出す
- `storage.tf`：サイトのファイルを置くバケットを作り、ロードバランサーからだけ読めるようにする
- `lb.tf`：CDN付きのロードバランサーと、HTTPSの証明書を作る
- `logging.tf`：ログを置く場所を作る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 変数の決まり（validation）と出力（output） | `variables.tf`で`html_ttl`を0〜300に限る。`outputs.tf`で`ip_address`などを出す |
| 2 | 文字列に、ほかのリソースの値を埋め込む | `storage.tf`で、バケットの名前の末尾に`random_id`を付ける |
| 3 | data：作らずに、読む | `storage.tf`で、プロジェクトの番号を読む |
| 4 | depends_on：参照がないときに、順番を決める | `storage.tf`で、最初のバックエンドバケットのあとに読み取りを許す |
| 5 | lifecycle：作り直しの順番を変える | `lb.tf`の証明書 |
| 6 | 書く順番と、STEPごとの確かめ | 8つのファイル全部 |

この設計では、00章で試した書き方に加えて、新しい書き方を5つ使います。先に、手元で小さく試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/01-web
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/01-web
touch main.tf
```

### 1. 変数の決まり（validation）と、出力（output）

**目的：** `variables.tf`では、HTMLのキャッシュの秒数`html_ttl`を受け取ります。まちがって大きな値を渡すと、直したページがなかなか届かないので、0〜300秒の外なら止めます。`outputs.tf`では、できたサイトのIPアドレスなどを、あとのコマンドで使えるように出します。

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

```hcl title="gcp/try/01-web/main.tf"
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

**目的：** Cloud Storageのバケットの名前は、世界中でほかの人と重なってはいけません。`storage.tf`は、名前の末尾にランダムな文字を付けて、重ならないようにします。

00章で試した`"${ }"`には、ほかのリソースの値も入れられます。バケットの名前は世界で1つでないといけないので、`random_id`（ランダムな値を作るリソース。`byte_length = 3`なら16進数で6文字）を末尾に付けます。

```hcl
name = "${var.name}-site-${random_id.suffix.hex}"   # 例：uitho-minato-site-3fa9c1
```

### 3. data：作らずに、読む

**目的：** ロードバランサーのサービスアカウントの名前には、プロジェクトの番号が入ります。番号をファイルへ書かずに、今のプロジェクトから読みます。

`data "種類" "名前" { … }`は、クラウドに何も作らずに、情報を読むブロックです。値は`data.種類.名前.属性`で使います。

この設計の`data "google_project" "this" {}`は、今のプロジェクトの情報を読みます。`data.google_project.this.number`で、プロジェクトの番号（IDとは別の、数字だけのもの）になります。これを使うと、ロードバランサーのサービスアカウントの名前（`service-番号@https-lb.iam.gserviceaccount.com`）を作れます。番号をファイルに書く必要はありません。

```hcl
member = "serviceAccount:service-${data.google_project.this.number}@https-lb.iam.gserviceaccount.com"
```

### 4. depends_on：参照がないときに、順番を決める

**目的：** ロードバランサーのサービスアカウントへの許可は、バックエンドバケットを参照していません。それでも、サービスアカウントができてから許したいので、作る順番を自分で決めます。

Terraformは、参照（`google_storage_bucket.site.name`など）から作る順番を決めます。参照がないのに順番が要るときは、`depends_on = [リソースの種類.名前]`で「これのあとに作る」と書きます。この設計では、ロードバランサーのサービスアカウントは、最初のバックエンドバケットができてから使えるようになります。そのため、そのあとで読み取りを許します。

```hcl
depends_on = [google_compute_backend_bucket.site]
```

### 5. lifecycle：作り直しの順番を変える

**目的：** 証明書を作り直すとき、ふつうの順番（古いものを消してから作る）では、使われている証明書を消せずに失敗します。新しいものを先に作る順番へ変えます。

`lifecycle { … }`は、Terraformの作り方・消し方を変えるブロックです（`=`を付けません）。証明書は、使われている間は消せません。そこで`create_before_destroy = true`にすると、作り直すときに「新しいものを先に作り、付け替えてから、古いものを消す」順番になります。新しいものと古いものが同時にあるので、名前がぶつからないよう、`name`ではなく`name_prefix`（頭だけ決めて、後ろは自動で付ける）を使います。

```hcl title="一般形"
resource "種類" "名前" {
  引数 = 値
  lifecycle {                       # 作り方・消し方を変える（= を付けない）
    create_before_destroy = true    # 新しいものを先に作ってから、古いものを消す
    ignore_changes        = [引数]  # クラウドの側で変わっても、元に戻さない
  }
}
```

```hcl
resource "google_compute_ssl_certificate" "site" {
  name_prefix = "${var.name}-cert-"
  ...
  lifecycle {
    create_before_destroy = true
  }
}
```

### 6. 書く順番と、STEPごとの確かめ

**目的：** 8つのファイルを一度に書いてから確かめると、どこがまちがっているか探しにくくなります。少しずつ書いて、そのたびに確かめる順番を決めておきます。

8つのファイルを、設計の順に書きます。STEPごとに、`terraform validate`で確かめます（00章のとおり、最初に`terraform init -backend=false`を1回）。

1. **STEP 1**：`versions.tf`・`backend.tf`・`providers.tf`・`variables.tf`
2. **STEP 2**：`storage.tf`。バックエンドバケットはまだないので、`validate`は「`google_compute_backend_bucket.site`がない」と言います（STEP 3で消えます）
3. **STEP 3**：`lb.tf`
4. **STEP 4**：`logging.tf`・`outputs.tf`

## 自分で書いてみよう　`CG01-WEB-003-H1`

**作るファイル：** `gcp/01-web/03-terraform/infra/`の8つの`.tf`

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/03-terraform/infra
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/03-terraform/infra
touch versions.tf backend.tf providers.tf variables.tf storage.tf lb.tf logging.tf outputs.tf
```

<!-- design:gcp/01-web/03-terraform/infra -->
**`infra/`の設計**

1. `versions.tf`：`hashicorp/google`（`~> 8.0`）、`hashicorp/random`（`~> 3.0`）、`hashicorp/tls`（`~> 4.0`）。
2. `backend.tf`：`backend "gcs"`に`prefix = "01-web"`。`bucket`は`-backend-config`で渡す。
3. `providers.tf`：`project = var.project_id`、`region = "asia-northeast1"`、`default_labels`。
4. `variables.tf`：`project_id`と`name`（既定`uitho-minato`）。
    `html_ttl`（既定60、`validation`で0〜300）と`log_retention_days`（既定90）。
5. `storage.tf`：
    - `data "google_project"`と`random_id`
    - サイトのバケット：`uniform_bucket_level_access`と`public_access_prevention = "enforced"`
    - 同じバケットに、バージョニングと`website`（`index.html`と`404.html`）
    - `google_storage_bucket_iam_member`：`https-lb`のサービスアカウントに`roles/storage.objectViewer`。番号は`data.google_project.this.number`から作り、`depends_on`でバックエンドバケットのあとにする
6. `lb.tf`：
    - バックエンドバケット：`enable_cdn`と`compression_mode = "AUTOMATIC"`
    - `cdn_policy`は`FORCE_CACHE_ALL`。`default_ttl`と`client_ttl`は`var.html_ttl`
    - `custom_response_headers`に、5つのセキュリティヘッダー
    - `Strict-Transport-Security`・`X-Content-Type-Options`・`X-Frame-Options`
    - `Referrer-Policy`・`Content-Security-Policy`
    - グローバルIPアドレス、練習用の自己署名の証明書（`tls_private_key`・`tls_self_signed_cert`・`google_compute_ssl_certificate`）
    - HTTPS：URLマップ → `google_compute_target_https_proxy` → 転送ルール（443、`EXTERNAL_MANAGED`）
    - HTTP：`default_url_redirect`（`https_redirect = true`）のURLマップ → HTTPプロキシ → 転送ルール（80）
7. `logging.tf`：`google_logging_project_bucket_config`（東京、`retention_days`）を作る。
    `google_logging_project_sink`で、`resource.type="http_load_balancer"`かつHTTPSの転送ルールの名前で絞って送る。
8. `outputs.tf`：`ip_address`・`site_bucket`・`url_map`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-WEB-003-H1
```

合格したら、本物で作ります。**ここから時間の料金がかかります。**

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/03-terraform/infra
gcloud services enable compute.googleapis.com logging.googleapis.com
export TF_VAR_project_id=練習用プロジェクトのID
terraform init -backend-config="bucket=自分の状態ファイルのバケット"
terraform apply
gcloud storage rsync -r ../../site "gs://$(terraform output -raw site_bucket)"
```

### 確かめる

自己署名の証明書なので、`curl`には`-k`（証明書の確認をしない）を付けます。本番では、市のドメインでGoogleマネージドの証明書を使います。実際の結果です（IPアドレスは例の値に替えています）。

```text
$ curl -skI https://203.0.113.20/
HTTP/2 200
via: 1.1 google
cache-control: public,max-age=60
age: 8
strict-transport-security: max-age=31536000; includeSubDomains
x-content-type-options: nosniff
x-frame-options: DENY
$ curl -sI http://203.0.113.20/shelters.html
HTTP/1.1 301 Moved Permanently
Location: https://203.0.113.20:443/shelters.html
$ curl -sI https://storage.googleapis.com/uitho-minato-site-xxxxxx/index.html
HTTP/2 403
$ curl -sk -D - https://203.0.113.20/old/page.html
HTTP/2 404 ...<h1>ページが見つかりません</h1>
```

更新の届き方も、02と同じように確かめました。無効化は`gcloud compute url-maps invalidate-cdn-cache`で行います。

```text
== 版2を置いた直後          → 3回とも 版1
== 無効化したあと           → 3回とも 版2
== 版3を置いた直後          → 3回とも 版2
== 65秒待った（TTL 60秒）   → 3回とも 版3
```

90日のログバケットにも、記録が届きました。

```text
$ gcloud logging read 'resource.type="http_load_balancer"' --bucket=uitho-minato-access-xxxxxx \
    --location=asia-northeast1 --view=_AllLogs --freshness=15m --limit=2 \
    --format="value(timestamp,httpRequest.status,jsonPayload.statusDetails)"
2026-12-22T17:08:39.509903Z    200    response_from_cache
2026-12-22T17:08:39.393094Z    200    response_from_cache_validated
```

!!! question "考えてみよう　`CG01-WEB-003-Q2`"

    高橋さんから「HTMLは早く変わってほしいけど、画像やCSSは長くキャッシュして、費用を下げたい」と言われました。

    - このレッスンの作り（バックエンドバケット1つ、`FORCE_CACHE_ALL`）のままでは、なぜ分けられないのですか。
    - 分ける方法を2つ挙げ、それぞれの手間と費用（転送ルールは増える？）を比べてください。

## Claudeと答え合わせしよう

```text
CG01-WEB-003-H1
infra/ の Terraform を見て、非公開・HTTPS・記録の90日に、足りない点がないか指摘してください。
```

!!! essential "ここが大事"

    - Google Cloudでは、CDNの前のロードバランサーを、転送ルール・プロキシ・URLマップ・バックエンドバケットで組み立てる
    - 非公開のバケットは、`https-lb`のサービスアカウントにだけ読ませる。キャッシュは`FORCE_CACHE_ALL`
    - 同じ要件でも、クラウドごとにできること・費用のかかり方が違う。表にして比べる
    - 転送ルールは待っているだけで料金がかかる。確かめたらすぐ消す

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `https-lb`のサービスアカウントが見つからない | バックエンドバケットを先に作ったか（`depends_on`） |
| 作った直後に404・502が返る | 数分待つ（今回はすぐに200になったが、時間がかかることがある） |
| 毎回`plan`に`max_ttl`の差分が出る | `FORCE_CACHE_ALL`では`max_ttl`を書かない |
| HTTPSで証明書のエラー | 自己署名の証明書なので、`curl -k`を使う。ブラウザでは警告が出る |

## 片付け

バージョニングしたバケットは、古い版も消してから`destroy`します。**バケットの名前を確かめてから**実行しましょう。

```bash
B=$(terraform output -raw site_bucket)     # 自分の練習用のバケットか、目で確かめる
gcloud storage rm "gs://$B/**" --all-versions
terraform destroy
gcloud compute forwarding-rules list       # 何も出なければ、時間の料金は止まっている
```

ログバケットは、消すと`DELETE_REQUESTED`の状態になり、7日後に完全に消えます（Cloud Loggingのドキュメント）。00章の`leftovers.sh`では、検索の反映の遅れのため、消したバケットもしばらく出ることがあります。`gcloud storage buckets list`でも確かめましょう。

!!! next "次のレベル"

    次のレッスンでは、職員が更新したページを、GitHub Actionsから自動で配ります。鍵をGitHubに置かずに、Workload Identity連携でGoogle Cloudにログインします。
