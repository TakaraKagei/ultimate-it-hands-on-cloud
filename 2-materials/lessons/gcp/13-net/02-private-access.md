---
id: CG01-NET-002
title: インターネットを通らずにつなぐ：外のIPアドレスを持たないサーバーと限定公開のGoogleアクセス
level: クラウド
area: ネットワーク
required: true
time_min: 150
cost: 約5円（e2-micro のサーバーを1時間ほど。限定公開の Google アクセスは無料）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Private Google Access"
    url: "https://cloud.google.com/vpc/docs/private-google-access"
  - title: "Configure Private Google Access"
    url: "https://cloud.google.com/vpc/docs/configure-private-google-access"
  - title: "Using IAP for TCP forwarding"
    url: "https://cloud.google.com/iap/docs/using-tcp-forwarding"
  - title: "Viewing serial port output"
    url: "https://cloud.google.com/compute/docs/troubleshooting/viewing-serial-port-output"
  - title: "Overview of VPC Service Controls"
    url: "https://cloud.google.com/vpc-service-controls/docs/overview"
---

# インターネットを通らずにつなぐ：外のIPアドレスを持たないサーバーと限定公開のGoogleアクセス

## このページでできるようになること

- 外のIPアドレスを持たないサーバーを作り、本当にどこへも届かないことを確かめられる
- 限定公開のGoogleアクセスで、Googleのサービスにだけ道を作れる
- 限定公開のGoogleアクセスが何を絞り、何を絞らないかを説明できる
- VPCの中から何に届くかを、プログラムで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/13-net/02-private-access/infra/` | 自分で作る（`CG01-NET-002-H1`） |
| `gcp/13-net/02-private-access/probe/probe.py` | 自分で作る（`CG01-NET-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約5円。e2-microのサーバーと10GBのディスクを1時間ほど。限定公開のGoogleアクセスは無料 |
| かかる時間 | 書くのに約1.5時間、確かめるのに約20分 |
| 必要なもの | gcloud・Terraform・Python |
| 作るもの | VPC、サブネット、ファイアウォールの規則、バケット2つ、サービスアカウント、サーバー1台。ラベル`project=uitho-cloud` |

!!! mydiagram "今回作るアーキテクチャ"

    13章の最初のレッスンで描いた自分の構成図（`gcp/13-net/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の本番 VPC の中（外の IP のないサーバーと、限定公開の Google アクセス）です
    - 図のサーバーから Cloud Storage への矢印に、どの設定で通るかを書きこもう

## 案件の場面

!!! case "本当に、インターネットに出ていないと言えますか"

    **長谷川さん：** 取引先に「インターネットは通していません」と説明したいんです。どうやって確かめればいいですか。
    **先輩 真壁さん：** 外のIPアドレスを持たないサーバーを作って、中から試せばいい。最初は何にも届かない。そこから、要る道だけを足していこう。

## まずイメージをつかもう

!!! analogy "例えると"

    外のIPアドレスを持たないサーバーは、**電話番号のない内線電話**です。

    - 外の番号（インターネット）には、かけられない
    - 限定公開のGoogleアクセスは、「Google の窓口にだけは、内線からかけてよい」という設定
    - 窓口に電話がつながっても、どの棚（バケット）を見せるかは、窓口の名簿（IAM）が決める

    **例えが合わないところ：** 内線電話は線を見ればわかりますが、この設定はサブネットの1つの項目です。だから、中から試して確かめます。

```mermaid
flowchart LR
  subgraph VPC["本番 VPC（カスタムモード）"]
    subgraph SN["サブネット 10.16.0.0/22<br>限定公開の Google アクセス"]
      VM["サーバー<br>（外の IP アドレスなし）"]
    end
  end
  GW["既定のインターネット<br>ゲートウェイへのルート"]
  GCS["Cloud Storage"]
  NET["インターネット"]
  VM --> GW --> GCS
  GW -. "Google 以外は通さない" .-> NET
```

## 仕組みを知ろう

### 1. 外のIPアドレスを持たないサーバー

サーバーの`network_interface`に`access_config`を書かなければ、外のIPアドレスは付きません。Cloud NATも作らなければ、サーバーからインターネットへは出られません。

管理者が入るときは、IAPのTCP転送を使います。ファイアウォールでは、IAPの範囲（`35.235.240.0/20`）からの22番だけを入れます。

### 2. 限定公開のGoogleアクセス

| 設定 | 外のIPアドレスがないサーバーから |
|---|---|
| 無効 | Cloud StorageなどのGoogleのAPIにも届かない |
| 有効（サブネットごと） | GoogleのAPIに届く。インターネットのほかの場所には届かない |

この設定も、`0.0.0.0/0`から既定のインターネットゲートウェイへのルートを使います。ルートを消すと、限定公開のGoogleアクセスも使えなくなりました。ルートがあっても、外のIPアドレスがなければ、Google以外には出られません。

### 3. 何を絞り、何を絞らないか

限定公開のGoogleアクセスは「Googleのサービスに届くか」を決めるだけです。**どのバケットを読めるか**は絞りません。このレッスンでも、ほかのバケットを読めました。

| 絞りたいこと | 使うもの |
|---|---|
| どのバケットを読めるか | IAM（サーバーのサービスアカウントに付ける役割） |
| プロジェクトの外へ持ち出させない | VPC Service Controls（組織が要る。この教材では説明だけ） |
| 決まった内側のIPアドレスでAPIを呼ぶ | Private Service Connectのエンドポイント（1つ1時間$0.01） |

AWSのエンドポイントのポリシーのように「この道ではこのバケットだけ」と決めるには、VPC Service Controlsを使います。

### 4. ネットワークがなくても、結果を読む

外に出られないサーバーは、ログをCloud Loggingに送れないことがあります。このレッスンでは、結果を**シリアルポート**に書き出し、`gcloud compute instances get-serial-port-output`で外から読みます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>限定公開のGoogleアクセス | 外のIPアドレスがないサーバーから、GoogleのAPIを使えるようにするサブネットの設定 |
| ☆IAPのTCP転送 | 外のIPアドレスがないサーバーに、Googleを通してSSHなどでつなぐ仕組み |
| ☆シリアルポートの出力 | サーバーの画面に出る文字。ネットワークがなくても、外から読める |
| ☆VPC Service Controls | プロジェクトの周りに境界を作り、データの持ち出しを止める仕組み |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、外部IPのないVMから、Cloud Storageに届くかを試す仕組みを作ります。`vpc.tf`のVMは、`startup-script`に書いたスクリプトで、試すプログラムを置いて動かします。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 何行もある文字列（ヒアドキュメント） | `vpc.tf`のVMの`startup-script` |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/13-net
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/13-net
```

**目的：** `startup-script`のスクリプトは何十行もあります。1行の文字列に`\n`を並べて書くと読めないので、ふつうのスクリプトと同じ見た目で書ける方法を使います。

何行もある文字列は、**ヒアドキュメント**で書きます。`<<-EOT`の次の行から、`EOT`だけの行までが、1つの文字列になります。`-`を付けると、行の頭の字下げをそろえて取り除くので、コードの字下げに合わせて書けます。中では`${ }`も使えます。

```hcl title="一般形"
名前 = <<-EOT
  1行目
  2行目（${式} も使える）
EOT
```

```hcl title="gcp/try/13-net/main.tf"
locals {
  name = "uitho"
  script = <<-EOT
    #!/bin/bash
    echo "${local.name} の見張り役を起動します"
  EOT
}
```

```console
$ terraform console
> local.script
<<EOT
#!/bin/bash
echo "uitho の見張り役を起動します"

EOT
> exit
```

設計の`startup-script`は、ヒアドキュメントでスクリプトを書きます。

## 自分で書いてみよう　`CG01-NET-002-H1`

**作るファイル：** `gcp/13-net/02-private-access/infra/`

<!-- design:gcp/13-net/02-private-access/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（google・random）、`providers.tf`（東京、ゾーン`asia-northeast1-a`、既定のラベル`lesson = "13-net"`）
    - `backend.tf`（接頭辞`13-net/private`）
    - `variables.tf`：`project_id`、名前の頭`uitho-yama`、`private_google_access`（既定は`true`）
2. `vpc.tf`：
    - VPC：`auto_create_subnetworks = false`
    - サブネット`10.16.0.0/22`（01で決めた範囲）：`private_ip_google_access = var.private_google_access`
    - ファイアウォール：IAPの範囲からの22番だけ
3. `storage.tf`：自分のバケットと、ほかのバケット。均一なアクセス、公開アクセスの防止。どちらにも`hello.txt`。
4. `probe.tf`：
    - サービスアカウントと、2つのバケットの`roles/storage.objectViewer`
    - サーバー：e2-micro、Debian 12、Shielded VM、`access_config`なし
    - メタデータ：`probe-py`（`probe.py`の中身）、2つのバケットの名前、`startup-script`（`probe.py`を取り出し、`systemd-run`で動かし続ける）
5. `outputs.tf`：サーバーの名前と、2つのバケットの名前。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-NET-002-H1
```

## 中から試すプログラム　`CG01-NET-002-H2`

**作るファイル：** `gcp/13-net/02-private-access/probe/probe.py`

<!-- design:gcp/13-net/02-private-access/probe/probe.py -->
**`probe.py`の設計**

1. `http_get(url, headers=None, timeout=5)`：GETして状態コード（数）を返す。`HTTPError`なら、その状態コード。つながらなければ`"TIMEOUT"`。
2. `object_url(bucket, name)`：Cloud StorageのJSON APIで、オブジェクトの中身を読むURL（`?alt=media`）。
3. `probe(get, token, data_bucket, outside_bucket)`：順に試して辞書を返す。
    - `gcs_get_own`・`gcs_get_outside`：`Authorization: Bearer <トークン>`を付ける
    - `internet`：`https://example.com/`。トークンは付けない
4. `run_once()`：メタデータサーバーからトークンとバケットの名前を読み、`probe`を呼ぶ。`PROBE {JSON}`の1行を、標準出力と`/dev/ttyS0`（シリアルポート）に書く。
5. `main`：`--loop`なら20秒ごとにくり返す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-NET-002-H2
```

## 使って確かめよう

### 1. 道のない状態

まず、限定公開のGoogleアクセスを無効にして作ります。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/13-net/02-private-access/infra
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply -var project_id=$(gcloud config get-value project) -var private_google_access=false   # 12個
```

1分ほど待って、シリアルポートを読みます。

```bash
gcloud compute instances get-serial-port-output uitho-yama-probe --zone asia-northeast1-a | grep "python3.*PROBE"
```

```text
… PROBE {"gcs_get_outside": "TIMEOUT", "gcs_get_own": "TIMEOUT", "internet": "TIMEOUT"}
```

Cloud Storageにも届きません。

### 2. 限定公開のGoogleアクセスを有効にする

```bash
terraform apply -var project_id=$(gcloud config get-value project)
```

```text
13:37:28 … PROBE {"gcs_get_outside": 200, "gcs_get_own": 200, "internet": "TIMEOUT"}
```

サブネットを変えてから約2秒後の試しで、Cloud Storageに届きました。インターネットには届きません。ほかのバケットも読めたのは、IAMで読む権限を付けているからです。

### 3. 既定のルートを消すと

既定のルート（`0.0.0.0/0`→既定のインターネットゲートウェイ）を、手で消してみます。

```bash
R=$(gcloud compute routes list --filter="network~uitho-yama-prod AND destRange=0.0.0.0/0" --format="value(name)")
gcloud compute routes delete $R --quiet
```

```text
13:40:19 … PROBE {"gcs_get_outside": "TIMEOUT", "gcs_get_own": "TIMEOUT", "internet": "TIMEOUT"}
```

Cloud Storageにも届かなくなりました。限定公開のGoogleアクセスも、このルートを使っています。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| シリアルポートに`PROBE`が出ない | 起動から1分ほど待つ。`startup-script`の行を探し、`probe.py`を取り出せたか |
| 有効にしてもCloud Storageが`TIMEOUT` | サブネットの`private_ip_google_access`。既定のルートを消していないか |
| `403`が返る | サービスアカウントに`roles/storage.objectViewer`があるか。サーバーの`scopes`が`cloud-platform`か |
| SSHでつなげない | IAPの範囲（`35.235.240.0/20`）からの22番を入れたか。`gcloud compute ssh --tunnel-through-iap`を使う |

!!! question "考えてみよう　`CG01-NET-002-Q1`"

    サーバーのサービスアカウントが乗っ取られたとします。

    - このレッスンの作りでは、データをどこへ持ち出せますか。
    - 持ち出しを止めるには、IAMとVPC Service Controlsで、それぞれ何をしますか。

!!! question "考えてみよう　`CG01-NET-002-Q2`"

    外に出られないサーバーで、OSの更新（`apt`）が必要になりました。

    - Cloud NATを足すと、何ができるようになり、何を心配しますか。
    - Cloud NATを使わずに更新する方法を考えてください（ヒント：Artifact Registryのリモートリポジトリ）。

## Claudeと答え合わせしよう

```text
CG01-NET-002-H1
infra/ を見て、長谷川さんが取引先に「インターネットは通していません」と説明するとき、根拠になる設定を一緒に挙げてください。
```

!!! essential "ここが大事"

    - 外のIPアドレスとCloud NATがなければ、サーバーからインターネットへは出られない
    - 限定公開のGoogleアクセスで、Googleのサービスにだけ道を作る
    - どのバケットを読めるかはIAM、持ち出しの防止はVPC Service Controlsで決める
    - 設定を読むだけでなく、中から試して確かめる

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/13-net/02-private-access/infra
terraform destroy -var project_id=$(gcloud config get-value project)
gcloud compute networks list --filter="name~uitho-yama" --format="value(name)"   # 空なら消えた
```

既定のルートを手で消していても、`terraform destroy`でVPCごと消えます。

!!! next "次のレッスン"

    次は、AWSとGoogle CloudをVPNでつなぎます。2つのクラウドの間に、BGPで道を教え合うトンネルを張ります。
