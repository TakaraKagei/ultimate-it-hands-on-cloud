---
id: C01-TIER-004
title: Google Cloudで作る：MIG・Cloud SQL・ロードバランサー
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

# Google Cloudで作る：MIG・Cloud SQL・ロードバランサー

## このページでできるようになること

- 同じ3層の構成を、Google Cloudのサービスで組み立てられる
- パスワードを、Terraformの状態ファイルにも残さずに作って渡せる（書き込み専用の属性）
- 自動修復（オートヒーリング）とロードバランサーのヘルスチェックを、役割で分けて設計できる
- AWSとGoogle Cloudの、同じ役割のサービスの違いを説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `02-tier/app/app.py` | 最初からある（03と同じアプリ） |
| `02-tier/04-gcp/infra/` | 自分で作る（`C01-TIER-004-H1`）：9個の`.tf`と`startup.sh` |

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

## 案件の場面

!!! case "もう1つのクラウドで"

    **PM 小野寺さん：** まるやまスーパーの親会社は、Google Cloudを使っているそうよ。「同じものを、Google Cloudで作るといくら、何が違う？」と聞かれたわ。
    **先輩 真壁さん：** 部品は1対1で対応するけど、細かいところが違う。とくに、データベースへの道の作り方と、サーバーを自動で直す仕組みの違いに気をつけよう。

## まずイメージをつかもう

| 役割 | AWS（03） | Google Cloud（このレッスン） |
|---|---|---|
| ネットワーク | VPC（リージョンの中）、サブネットはゾーンごと | VPC（グローバル）、サブネットはリージョンごと（ゾーンをまたぐ） |
| 外への出口 | リージョナルNAT | Cloud Router + Cloud NAT |
| サーバーの集まり | Auto Scalingグループ + 起動テンプレート | リージョンのマネージドインスタンスグループ（MIG）+ インスタンステンプレート |
| ロードバランサー | ALB（リージョン） | グローバル外部アプリケーションロードバランサー |
| データベース | RDS Multi-AZ | Cloud SQLの高可用性構成（REGIONAL） |
| データベースへの道 | データベースのサブネット | プライベートサービスアクセス（VPCピアリング） |
| パスワード | RDSが作り、Secrets Managerに置く | 書き込み専用の属性で作り、Secret Managerに置く |
| 中に入る | Session Manager | IAP経由のSSH（OS Login） |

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

AWSでは、RDSがパスワードを作ってくれました。Cloud SQLのユーザーには、その仕組みがありません。Terraformでパスワードを作ると、ふつうは状態ファイルに残ってしまいます。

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

AWSでは`verify-full`（証明書と接続先の名前）で確かめました。Cloud SQLの既定の認証局（インスタンスごとの認証局）は、インスタンスごとに別です。Cloud SQLのドキュメントによると、この場合は認証局を確かめれば、相手のインスタンスまで確かめたことになります。名前での確かめ（`verify-full`）は、共有の認証局などを使う場合に勧められています。そこで`sslmode=verify-ca`にし、インスタンスの認証局の証明書（`server_ca_cert`）をメタデータで渡します。

### 4. 自動修復とロードバランサーのヘルスチェックを分ける

MIGの自動修復は、ヘルスチェックに落ちたVMを**作り直します**。ロードバランサーのヘルスチェックは、落ちたVMに**振り分けないだけ**です。同じ「データベースまで確かめる」ヘルスチェックを両方に使うと、どうなるでしょうか。これは、下の「確かめる」で実際に起きたことです。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>マネージドインスタンスグループ（MIG） | 同じテンプレートから作ったVMの集まり。台数を保ち、自動修復し、少しずつ入れ替える |
| <span class="term-star">★</span>自動修復（Autohealing） | ヘルスチェックに落ちたVMを、MIGが作り直す仕組み |
| ☆プライベートサービスアクセス | Googleが管理するサービス（Cloud SQLなど）に、VPCピアリングでプライベートにつなぐ仕組み |
| ☆書き込み専用の属性（Write-only argument） | Terraformが、値を使うが状態ファイルやプランに保存しない属性 |

!!! question "考えてみよう　`C01-TIER-004-Q1`"

    db-f1-microは、Cloud SQLのドキュメントで「SLAの対象外。テストと開発のためのもの」とされています。

    - 練習でdb-f1-microを使ったのはなぜですか。本番のまるやまスーパーでは、どう提案しますか。
    - AWSのdb.t4g.microと比べて、費用の比べ方で気をつけることは何ですか。

## 自分で書いてみよう　`C01-TIER-004-H1`

**作るファイル：** `02-tier/04-gcp/infra/`の10個

<!-- design:02-tier/04-gcp/infra -->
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
python check.py C01-TIER-004-H1
cd 02-tier/04-gcp/infra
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

!!! question "考えてみよう　`C01-TIER-004-Q2`"

    今回、Cloud SQLの切り替えにかかった時間は、25秒・3分15秒・28秒と、ばらつきました。Cloud SQLのドキュメントには、切り替えのあと、接続できるようになるまで約60秒かかるとあります。

    - お客さまへの報告で、「切り替えは約30秒」と書いてよいですか。
    - AWSのRDSで測った結果（約11秒）と比べて、「AWSのほうが速い」と言ってよいですか。

## Claudeと答え合わせしよう

```text
C01-TIER-004-H1
infra/ の Terraform を見て、03（AWS）と比べて、守りが弱くなっているところを指摘してください。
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

    次のレッスンでは、AWSの環境で、サーバーの停止・データベースの切り替え・時間を指定した復元・全台の入れ替えを試し、報告にまとめます。
