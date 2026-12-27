---
id: CG01-START-003
title: 道具をそろえる
level: クラウド
area: クラウド特化の始め方
required: true
time_min: 120
cost: ほぼ0円（状態ファイルを置くバケット。数KBのファイルだけ）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Managing gcloud CLI configurations"
    url: "https://cloud.google.com/sdk/docs/configurations"
  - title: "Set up Application Default Credentials（Google Cloud）"
    url: "https://cloud.google.com/docs/authentication/provide-credentials-adc"
  - title: "Backend Type: gcs（Terraform）"
    url: "https://developer.hashicorp.com/terraform/language/backend/gcs"
  - title: "Searching resources（Cloud Asset Inventory）"
    url: "https://cloud.google.com/asset-inventory/docs/searching-resources"
  - title: "Use Claude Code with Chrome"
    url: "https://code.claude.com/docs/en/chrome"
---

# 道具をそろえる

## このページでできるようになること

- gcloudの構成を分け、練習用のプロジェクトだけを操作できるように設定できる
- Terraformの**状態ファイル**を、Cloud Storageのバケットに安全に置ける
- 作るものすべてに印が付くように、Terraformを書ける
- 印を手がかりに、消し忘れをプロジェクトの中で探せる
- コンソールの操作で迷ったときに、Claude in Chromeに画面を見てもらう準備ができる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/00-start/03-tools/infra/` | 自分で作る（`CG01-START-003-H1`）：`versions.tf`・`backend.tf`・`providers.tf`・`main.tf` |
| `gcp/00-start/03-tools/leftovers.sh` | 自分で作る（`CG01-START-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。状態ファイル（数KB）を置くバケットだけが残る。Pub/Subのトピックは無料で、確かめたらすぐ消す |
| 必要な権限 | 練習用プロジェクトの編集者以上 |
| 使う道具 | Google Cloud CLI（gcloud）、Terraform 1.10以上 |
| 残すもの | 状態ファイルのバケット1つ（クラウド編の間ずっと使う） |

## 案件の場面

!!! case "入社3日目　道具をそろえる"

    **先輩 真壁さん：** コンソールで作るのは分かりやすいけど、お客さまに納めるときは、同じものを何度でも作り直せるように、Terraformで書くのがうちの決まり。
    もう1つ大事なのが**状態ファイル**。Terraformが「何を作ったか」を覚えておくファイルで、これを自分のパソコンにだけ置くと、パソコンが壊れたら、作ったものを管理できなくなる。最初に、置き場所をクラウドに作っておこう。

!!! info "初級・中級の復習"

    中級の「[Terraformの状態ファイル](https://takarakagei.github.io/ultimate-it-hands-on-intermediate/intermediate/10-devops/03-terraform-state/)」で、stateの役目と、ロックの考え方を学びました。ここでは、それを本物のCloud Storageに置きます。

## まずイメージをつかもう

!!! analogy "例えると"

    状態ファイルは、**倉庫の在庫台帳**です。Terraformは、台帳と本物の棚を見比べて「足りないものを作る」「要らないものを消す」を決めます。

    - 台帳を自分の机にだけ置く：机がなくなると、何を作ったか分からなくなる
    - 台帳を共有の金庫（バケット）に置く：だれでも同じ台帳を見られる。古い版も残る（バージョニング）
    - ロック：2人が同時に台帳を書き換えないように、使っている間は鍵をかける

    **例えが合わないところ：** 本物の台帳と違い、状態ファイルには、パスワードなどの**秘密の値**がそのまま入ることがあります。だから、金庫は公開せず、暗号化します。

```mermaid
flowchart LR
  T["terraform plan / apply"] -->|"読む・書く<br>ロックする"| S[("状態ファイル<br>Cloud Storage<br>非公開・暗号化・版を残す")]
  T -->|"作る・変える・消す<br>印を付ける"| R["クラウドのリソース<br>project=uitho-cloud"]
  L["leftovers.sh"] -->|"印で探す"| R
```

## 仕組みを知ろう

### 1. gcloudは、練習用のプロジェクトだけに向ける

gcloudの「構成（configuration）」を分けると、ほかのプロジェクトと混ざりません。

```bash
gcloud config configurations create uitho     # 練習用の構成を作る
gcloud config set project 練習用プロジェクトのID
gcloud config set compute/region asia-northeast1
gcloud config configurations list
```

```text
NAME     IS_ACTIVE  PROJECT
default  False      （ほかのプロジェクト）
uitho    True       uitho-cloud-xxxxxx
```

Terraformは、gcloud自身のログインとは別に、プログラムが使う認証情報（ADC）を使います。`gcloud auth application-default login`で用意します。どちらのログインも、得られる鍵は短い時間で切れ、自動で更新されます。

### 2. 状態ファイルのバケットを作る

状態ファイルのバケットは、Terraformで作るものを管理する**前**に必要なので、CLIで作ります。

```bash
# 名前は世界で1つ。末尾を自分で変える
gcloud storage buckets create gs://uitho-tfstate-xxxxxx --location=asia-northeast1 \
  --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets update gs://uitho-tfstate-xxxxxx --versioning --update-labels=project=uitho-cloud
```

作ったバケットの設定を確かめた結果です。Cloud Storageは、何も指定しなくても、保存するデータがGoogleの管理する鍵で暗号化されます。

```text
# gcloud storage buckets describe
location: ASIA-NORTHEAST1
public_access_prevention: enforced
uniform_bucket_level_access: true
versioning_enabled: true
```

### 3. Terraformのファイルを4つに分ける

| ファイル | 書くこと |
|---|---|
| `versions.tf` | Terraformとプロバイダーのバージョン |
| `backend.tf` | 状態ファイルの置き場所 |
| `providers.tf` | リージョン、全部に付ける印、変数 |
| `main.tf` | 作るもの |

- **バージョンの固定**：`version = "~> 6.0"`は「6.x なら上げてよい、7にはしない」の意味です。大きな番号が変わると、書き方も変わることがあります
- **ロック**：`gcs`のバックエンドは、ロックを自動で行います（バケットの中に、ロック用のファイルを置きます）
- **印を全部に付ける**：`provider "google"`の`default_labels`に書くと、そのプロバイダーで作る、ラベルを付けられるすべてのリソースに付きます

### 4. 消し忘れを、印で探す

`gcloud asset search-all-resources`（Cloud Asset Inventory）で、プロジェクトの中の、ラベルの付いたものを探せます。リージョンをまたいで、まとめて探せます。使う前に、練習用のプロジェクトで`cloudasset.googleapis.com`（Cloud Asset API）を有効にします。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>リモートの状態ファイル（Remote state） | Terraformの状態ファイルを、Cloud Storageなどの共有の場所に置くこと |
| <span class="term-star">★</span>状態のロック（State locking） | 2人が同時に`apply`して状態ファイルを壊さないように、使っている間は鍵をかけること |
| ☆ADC（Application Default Credentials） | Google Cloudで、プログラムやTerraformが自動で探して使う認証情報 |
| ☆gcloudの構成（Configuration） | gcloudの、プロジェクト・リージョン・アカウントの組。切り替えて使う |
| ☆Cloud Asset Inventory | プロジェクトの中のリソースを、種類やラベルで検索できるサービス |

!!! question "考えてみよう　`CG01-START-003-Q1`"

    チームの新人が、状態ファイル（`terraform.tfstate`）を、ほかのファイルと一緒にGitHubにpushしようとしています。

    - これが危ない理由を、2つ挙げてください（1つは「秘密」、もう1つは「チームで使うとき」の観点で）。
    - 状態ファイルのバケットを、Terraformの同じ`main.tf`の中で作らないのはなぜですか。

## 自分で書いてみよう　`CG01-START-003-H1`

状態ファイルをCloud Storageのバケットに置き、作るものすべてに印が付くTerraformを書きます。作るものは、費用のかからないPub/Subのトピック1つにします。

```mermaid
flowchart LR
  GV["versions.tf<br>google ~> 8.0"] --- GB["backend.tf<br>gcs"] --- GP["providers.tf<br>default_labels・変数"] --- GM["main.tf<br>Pub/Subトピック"]
```

**作るファイル：** `gcp/00-start/03-tools/infra/`の4つのファイル

<!-- design:gcp/00-start/03-tools/infra -->
**`infra/`の設計**

1. `versions.tf`：`required_version = ">= 1.10"`。プロバイダーは`hashicorp/google`の`"~> 8.0"`。
2. `backend.tf`：`backend "gcs"`に、`bucket`（自分のバケット）と`prefix`（`00-start`）。
3. `providers.tf`：`project = var.project_id`・`region = "asia-northeast1"`を書く。
    `default_labels`で、`project = "uitho-cloud"`と`lesson = "00-start"`を付ける。
4. 同じ`providers.tf`に`variable "project_id"`を書き、IDはファイルに書かない（`TF_VAR_project_id`で渡す）。
5. `main.tf`：`google_pubsub_topic`を1つ（名前は`uitho-hello`）。
<!-- /design -->

書けたら、まずファイルの中身を確かめます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-START-003-H1
```

合格したら、本物で作って、確かめて、消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/00-start/03-tools/infra
gcloud auth application-default login     # 初めてのときだけ
export TF_VAR_project_id=練習用プロジェクトのID
terraform init
terraform plan -out=tfplan      # 何が作られるかを読む
terraform apply tfplan
gcloud pubsub topics describe uitho-hello --format="yaml(labels)"
```

```text
labels:
  goog-terraform-provisioned: 'true'
  lesson: 00-start
  project: uitho-cloud
```

`goog-terraform-provisioned`は、Terraformで作ったことを示すラベルで、Googleのプロバイダーが自動で付けます。

## 自分で書いてみよう　`CG01-START-003-H2`

印を手がかりに、消し忘れを探すスクリプトを書きます。**探すだけで、消しません**。

**作るファイル：** `gcp/00-start/03-tools/leftovers.sh`

<!-- design:gcp/00-start/03-tools/leftovers.sh -->
**`leftovers.sh`の設計**

1. `gcloud asset search-all-resources`で、種類と名前を表示する。
    `--scope="projects/$PROJECT_ID"`と`--query="labels.project=uitho-cloud"`で絞る。
2. プロジェクトのIDは、ファイルに書かない（環境変数`PROJECT_ID`で渡す）。
3. 消すコマンドは入れない。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-START-003-H2
```

合格したら、`terraform destroy`で消し、本物で実行します。残るのは、状態ファイルのバケットとプロジェクトだけのはずです（予算は請求先アカウントにあるので、ここには出ません）。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/00-start/03-tools
(cd infra && terraform destroy)
PROJECT_ID=練習用プロジェクトのID ./leftovers.sh
```

```text
== Google Cloud：ラベル project=uitho-cloud が付いたもの
ASSET_TYPE                                   DISPLAY_NAME
storage.googleapis.com/Bucket                uitho-tfstate-xxxxxx
cloudresourcemanager.googleapis.com/Project  UITHO Cloud Course
```

!!! warning "検索の結果には、少し遅れがある"

    Cloud Asset Inventoryの検索は、作ってすぐ・消してすぐだと、まだ反映されていないことがあります。この練習では、トピックが検索に出るまで30秒ほどかかりました。消したはずのものが出たら、少し待ってからもう一度実行しましょう。

## コンソールで迷ったら：Claude in Chrome

このコースのコンソールの手順は、文字で書いています。画面の表示はよく変わるので、「書いてあるボタンが見つからない」ときは、Claude CodeとChromeをつなぐと、Claudeに画面を見てもらいながら進められます。

1. Chrome（またはEdgeなどのChromium系のブラウザ）に、Chromeウェブストアから「Claude in Chrome」拡張機能（1.0.36以上）を入れる
2. Claude Codeを`claude --chrome`で起動する（起動中なら`/chrome`）
3. 「Google Cloudのコンソールで、予算の画面を開いて、どこに金額を入れるか教えて」のように頼む

!!! warning "Claude in Chromeを使うときの注意"

    - AnthropicのPro・Max・Ultra・Team・Enterpriseのプランが必要です。APIキーでのログインや、Amazon Bedrockなどの経由では使えません。WSLでも使えません
    - Claudeは、あなたのブラウザのログイン状態を使います。クラウドへの**ログイン・MFA・支払いの情報の入力は、必ず自分で**行ってください。ログインの画面では、Claudeは止まってあなたに任せます
    - 「作成」「削除」などのボタンを押す前に、何をするのかを自分で読んで確かめましょう

## Claudeと答え合わせしよう

```text
CG01-START-003-H1
infra/ の Terraform と plan の結果を見て、チームで使うときに困るところがないか見てください。
```

!!! essential "ここが大事"

    - 状態ファイルは、非公開・暗号化・バージョニングのバケットに置き、ロックする
    - 状態ファイルのバケットは、Terraformで管理するものの外（先）に作る
    - `default_labels`で、作るものすべてに印を付ける
    - プロバイダーのバージョンは、大きな番号を固定する
    - 消し忘れは、印で探す。探すスクリプトでは消さない

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `terraform init`で`403`（Cloud Storage） | `bucket`の名前。ADCでログインした人が、そのバケットを読み書きできるか |
| Googleのプロバイダーで認証のエラー | `gcloud auth application-default login`をしたか。gcloudのログインとは別に要る |
| `Error acquiring the state lock` | ほかの`terraform`が動いていないか。止まったのが確かなら、表示されたIDで`terraform force-unlock` |
| `gcloud asset search-all-resources`でAPIのエラー | 練習用のプロジェクトで`cloudasset.googleapis.com`を有効にしたか |

## 片付け

1. `infra/`で`terraform destroy`を実行する
2. `leftovers.sh`で、状態ファイルのバケットとプロジェクトだけが残っていることを確かめる
3. 状態ファイルのバケットは、クラウド編の間ずっと使うので**残す**（16章の最後で消す）

!!! next "次のレベル"

    これで、案件を進める準備ができました。次の01章では、みなと市の防災情報サイトの案件を、要件から組み立てます。
