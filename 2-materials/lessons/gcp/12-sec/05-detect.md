---
id: CG01-SEC-005
title: ☆設定の誤りと強すぎる権限に気づく：Cloud Asset Inventory（Security Command Centerの代わりに）
level: クラウド
area: セキュリティとコンプライアンス
required: false
time_min: 150
cost: 無料（Cloud Asset Inventory は無料。Pub/Sub は毎月10GiBまで無料。確かめたらその日のうちに消す）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Security Command Center overview"
    url: "https://cloud.google.com/security-command-center/docs/security-command-center-overview"
  - title: "Vulnerability findings（Security Health Analytics）"
    url: "https://cloud.google.com/security-command-center/docs/concepts-vulnerabilities-findings"
  - title: "Monitor asset changes（Cloud Asset Inventory real-time feeds）"
    url: "https://cloud.google.com/asset-inventory/docs/monitoring-asset-changes"
  - title: "Monitor asset changes with conditions"
    url: "https://cloud.google.com/asset-inventory/docs/monitoring-asset-changes-with-condition"
  - title: "Search IAM policies"
    url: "https://cloud.google.com/asset-inventory/docs/searching-iam-policies"
  - title: "Cloud Asset Inventory pricing"
    url: "https://cloud.google.com/asset-inventory/pricing"
---

# ☆設定の誤りと強すぎる権限に気づく：Cloud Asset Inventory（Security Command Centerの代わりに）

このレッスンは**任意**です。Google Cloudで設定の誤りを見つけるサービスは、Security Command Centerです。ただし、使うには**組織**が要ります。この教材のように、組織のないプロジェクトでは使えません。そこで、無料のCloud Asset Inventoryで、同じ考え方の仕組みを自分で作ります。

## このページでできるようになること

- Security Command Centerの役割と、使うための条件（組織・ティア）を説明できる
- Cloud Asset Inventoryのフィードで、危ない変更（SSHを開ける・基本ロールを付ける）を数秒で知れる
- 検索で、プロジェクトにある設定の誤りと強すぎる権限を探し、急ぐ順に並べられる
- 直さないと決めたものを、理由と期限つきで受け入れられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/12-sec/05-detect/infra/` | 自分で作る（`CG01-SEC-005-H1`） |
| `gcp/12-sec/05-detect/read_findings.py` | 用意したもの。フィードがPub/Subに送ったものを読む |
| `gcp/12-sec/data/detect/` | 練習用の検索の結果と、受け入れたものの一覧 |
| `gcp/12-sec/05-detect/scan.py`・`results.yml` | 自分で作る（`CG01-SEC-005-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。Cloud Asset Inventoryは無料。Pub/Subは毎月10GiBまで無料 |
| かかる時間 | 書くのに約1時間、確かめるのに約1時間（フィードは、作ってから効くまで最大10分） |
| 必要なもの | gcloud・Terraform・Python（PyYAML）。01〜04の環境は要らない |
| 作るもの | フィード3つ、Pub/Subのトピックとサブスクリプション。試しに、ネットワーク・ファイアウォールのルール・サービスアカウントを作って消す |

!!! warning "プロジェクトのIAMポリシーを、試しに変えます"

    H2では、試しに作ったサービスアカウントに「閲覧者」を付け、すぐに外します。学習用のプロジェクトで試します。

!!! mydiagram "今回作るアーキテクチャ"

    12章の最初のレッスンで描いた自分の構成図（`gcp/12-sec/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図に、設定の誤りと強すぎる権限に気づく仕組み（Cloud Asset Inventory のフィード）を描き足します
    - 設計で「今回しない」とした検知を、どんな条件なら入れるかを、図の横に書こう

## 案件の場面

!!! case "うちに合わない設定は、ほかにありませんか"

    **院長 青葉先生：** 保険証の写真は、もうだれでも見られる設定ではないのですね。ほかに、同じような設定は残っていませんか。
    **委託先 桐生さん：** 一つずつ画面で見れば分かりますが……。
    **先輩 真壁さん：** 画面で見るのでは、続きません。設定の一覧を検索して、誤りを探す仕組みを作ろう。危ない変更は、起きたときにすぐ知りたい。

## まずイメージをつかもう

!!! analogy "例えると"

    Cloud Asset Inventoryは、**病院の備品の台帳**です。

    - 台帳を検索すれば、「鍵のかかっていない棚」を一度に探せる（検索）
    - 台帳が書き換わるたびに、決めた条件に合えば知らせる（フィード）。たとえば「外から開けられる扉が増えた」
    - 「この棚は、院長の判断で鍵をかけない」と決めたものは、理由と見直す日を書いておく（受け入れ）

    **例えが合わないところ：** 台帳が知らせるのは、設定の変化だけです。だれかが扉を通ったこと（データを読んだこと）は、03の監査ログで見ます。

```mermaid
flowchart LR
  CH["設定の変化<br>（ファイアウォール・IAM）"] --> CAI["Cloud Asset Inventory"]
  CAI -- "条件に合う変化<br>（フィード）" --> PS["Pub/Sub"]
  PS --> R["read_findings.py"]
  CAI -- "検索" --> SC["scan.py<br>急ぐ順に並べる"]
  AC["受け入れたもの<br>（理由と期限）"] --> SC
  SCC["Security Command Center<br>（組織があれば）"] -. "同じ考え方" .-> SC
```

## 仕組みを知ろう

### 1. Security Command Center

Security Command Centerは、設定の誤りや怪しい動きを見つけて、1か所にまとめるサービスです。設定の誤りを見つける部分を**Security Health Analytics**と呼びます。

| ティア | 内容 |
|---|---|
| Standard | 無料。見つける種類が限られる |
| Premium | 有料（30日の試用あり）。見つける種類が増え、プロジェクトの単位でも使える |
| Enterprise | 組織だけ。2027年5月21日に終わる予定（非推奨） |

使うときの注意が2つあります。

- プロジェクトで有効にするにも、そのプロジェクトが組織に属している必要がある
- 一度有効にしたものを止めるときは、Cloud Customer Careに連絡しなければならない場合がある

本番のクリニックで組織を作ったら、Standardから有効にすることを勧めます。

### 2. Security Health Analytics が見つけるものの例

このレッスンの`scan.py`は、次の分類の名前に合わせます。判定は、公式のものを簡単にしたものです。

| 分類 | 見つけるもの | ティア |
|---|---|---|
| `OPEN_SSH_PORT` | インターネットから22番（SSH）に入れるファイアウォールのルール | Standard・Premium |
| `OPEN_RDP_PORT` | インターネットから3389番（リモートデスクトップ）に入れるルール | Standard・Premium |
| `OPEN_FIREWALL` | インターネットに開いたルール。ICMP・tcp:22・tcp:443・tcp:3389・udp:3389・sctp:22は除く | Standard・Premium |
| `PUBLIC_BUCKET_ACL` | だれでも読めるバケット | Standard・Premium |
| `PRIMITIVE_ROLES_USED` | 基本ロール（オーナー・編集者・閲覧者）が付いている | Premium |
| `USER_MANAGED_SERVICE_ACCOUNT_KEY` | 利用者が管理するサービスアカウントの鍵がある | Premium |

### 3. Cloud Asset Inventory：検索とフィード

Cloud Asset Inventoryは、プロジェクトのリソースとIAMポリシーの一覧を持っています。使い方は2つです。

| 使い方 | すること | このレッスン |
|---|---|---|
| 検索 | `search-all-resources`・`search-all-iam-policies`で、いまの設定を探す | `scan.py`で、設定の誤りを探す |
| フィード | 設定が変わったとき、条件に合えばPub/Subに送る | 危ない変更を、すぐ知る |

フィードの条件は、CEL（Common Expression Language）で書きます。変わったあとのものは`temporal_asset.asset`、前のものは`temporal_asset.prior_asset`で読みます。

```text
!temporal_asset.deleted &&
has(temporal_asset.asset.resource.data.sourceRanges) &&
temporal_asset.asset.resource.data.sourceRanges.exists(r, r == "0.0.0.0/0")
```

条件を書くときの注意が3つあります。

- `resource.data`のフィールドは、APIと同じ名前で書く（`sourceRanges`・`IPProtocol`）
- ないフィールドを読むと評価が失敗し、知らせは届かない。`has()`で先に確かめる
- フィードを作ってから効くまで、最大10分かかる

フィードは、変わったものを送ります。設定の誤りが前からあるかは、検索で探します。両方を組み合わせます。

### 4. 基本ロールと、既定のネットワーク

基本ロール（`roles/owner`・`roles/editor`・`roles/viewer`）は、とても広い権限です。たとえば「閲覧者」でも、プロジェクトのほとんどの設定が読めます。仕事に合わせて、事前定義ロールへ替えます。

新しいプロジェクトには、最初から次のものが入っていることがあります。

- 既定のネットワーク（`default`）と、SSH・RDPをインターネットに開けたルール
- 編集者のロールが付いた、既定のサービスアカウント

この教材のプロジェクトにも、どちらもありました。`scan.py`で見つかったら、直すか、理由をつけて受け入れるかを決めます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆Security Command Center | 設定の誤りや怪しい動きを見つけてまとめる、Google Cloudのサービス。組織が要る |
| ☆Cloud Asset Inventory | リソースとIAMポリシーの一覧。検索と、変化の知らせ（フィード）ができる。無料 |
| ☆フィード | 設定が変わったとき、条件に合えばPub/Subに送る仕組み |
| ☆基本ロール | オーナー・編集者・閲覧者。広すぎるので、事前定義ロールに替える |
| ☆受け入れ（リスクの受容） | 直さないと決めること。理由と、見直す期限を書いておく |

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`infra/`の`.tf`ファイルで、プロジェクトの変化を見張るフィード（Cloud Asset Inventory）を作ります。

- `variables.tf`：知らせたい基本ロール（オーナー・編集者・閲覧者）を、リストで受け取る
- `feeds.tf`：条件の式を書いたフィードと、知らせを受けるPub/Subを作る

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 文字列のリストの種類（`list(string)`） | `variables.tf`の基本ロールのリスト |
| 2 | 前後の空白と改行を取る（`trimspace`） | `feeds.tf`で、ヒアドキュメントで書いた条件の式を渡す |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/12-sec
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/12-sec
```

**目的：** 知らせたい基本ロールは3つあるので、1つの変数にリストで受け取ります。また、`feeds.tf`の条件の式は長いのでヒアドキュメントで書き、最後に付く改行を取り除いてから渡します。

`variable`の`type = list(string)`は、「文字列のリスト」という種類です。

`trimspace(文字列)`は、文字列の前後の空白と改行を取り除きます。ヒアドキュメント（`<<-EOT`から`EOT`まで。13章でも使います）で書いた条件の式は、最後に改行が付くので、取り除いてから渡します。

```hcl title="一般形"
名前 = <<-EOT
  1行目
  2行目（${式} も使える）
EOT
```

```hcl title="gcp/try/12-sec/main.tf"
locals {
  expression = <<-EOT
    temporal_asset.deleted == false
  EOT
}
```

```console
$ terraform console
> local.expression
<<EOT
temporal_asset.deleted == false

EOT
> trimspace(local.expression)
"temporal_asset.deleted == false"
> exit
```

`<<-EOT`の`-`は、行の頭の字下げをそろえて取り除く印です。

条件の式の中の`has(…)`や`.exists(…)`は、Terraformの関数ではなく、Cloud Asset Inventoryの条件の書き方（CEL）です。Terraformは、ただの文字列として渡します。

## 自分で書いてみよう　`CG01-SEC-005-H1`

**作るファイル：** `gcp/12-sec/05-detect/infra/`

<!-- design:gcp/12-sec/05-detect/infra/ -->
**`infra/`の設計**

1. 基本のファイル：03と同じ（`google`と`google-beta`）。`backend.tf`のプレフィックスは`12-sec/detect`。
2. `variables.tf`：プロジェクトID、名前の頭、新しく付けたら知らせる基本ロール（`roles/owner`・`roles/editor`・`roles/viewer`）。
3. `feeds.tf`：
    - Cloud Asset InventoryのAPI（消すときに止めない）
    - Pub/Subのトピックとサブスクリプション（`uitho-aoba-asset-findings`）
    - サービスエージェント：`google_project_service_identity`で作り、このトピックへの`roles/pubsub.publisher`だけを付ける
    - フィード3つ（`google_cloud_asset_project_feed`、`billing_project`は自分のプロジェクト）
        - `open-ssh`：`RESOURCE`、`compute.googleapis.com/Firewall`。消したものを除き、送り元に`0.0.0.0/0`があり、22番か全部を開けている
        - `basic-role-granted`：`IAM_POLICY`、`cloudresourcemanager.googleapis.com/Project`。前のポリシーにないメンバーへ、基本ロールが付いた
        - `public-bucket`：`IAM_POLICY`、`storage.googleapis.com/Bucket`。`allUsers`か`allAuthenticatedUsers`がある
4. `outputs.tf`：サブスクリプション、フィードの名前。
<!-- /design -->

基本ロールの条件は、前からあったメンバーでは知らせないようにします。持ち主のように、前から付いている人がいるからです。

```text
temporal_asset.asset.iam_policy.bindings.exists(b,
  b.role in ["roles/owner", "roles/editor", "roles/viewer"] &&
  b.members.exists(m,
    temporal_asset.prior_asset_state != google.cloud.asset.v1.TemporalAsset.PriorAssetState.PRESENT ||
    !temporal_asset.prior_asset.iam_policy.bindings.exists(p, p.role == b.role && m in p.members)))
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-005-H1
cd gcp/12-sec/05-detect/infra
echo "project_id = \"$(gcloud config get-value project)\"" > terraform.tfvars
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply                      # 8個。約20秒
```

作ってすぐ、フィードごとに1通、あいさつが届きます。

```bash
cd ..
SUB=$(terraform -chdir=infra output -raw subscription)
python read_findings.py $SUB 30
```

```text
+  0秒  （はじめのあいさつ）uitho-aoba-basic-role-granted
（略）
3 件
```

## 確かめて、並べよう　`CG01-SEC-005-H2`

### 危ない変更を起こす

フィードを作ってから、**10分ほど待ちます**。この教材を作ったときは、作って約1分で作ったルールは届きませんでした。約11分あとに作ったルールは、2秒で届きました。

サーバーは作らないので、費用はかかりません。

```bash
gcloud compute networks create uitho-aoba-scan-vpc --subnet-mode=custom
gcloud compute firewall-rules create uitho-aoba-open-ssh --network=uitho-aoba-scan-vpc \
  --direction=INGRESS --allow=tcp:22 --source-ranges=0.0.0.0/0
python read_findings.py $SUB 60
```

```text
+  2秒  compute.googleapis.com/Firewall  uitho-aoba-open-ssh  前の状態=DOES_NOT_EXIST
1 件
```

送り元をIAPの範囲に絞ると、届きません。開けたままで説明だけ変えたときは、また届きました。

```bash
gcloud compute firewall-rules update uitho-aoba-open-ssh --source-ranges=35.235.240.0/20
python read_findings.py $SUB 60                      # 0 件
```

サービスアカウントを作り、「閲覧者」を付けます。この教材を作ったときは、約1秒で届きました。確かめたら、すぐ外します。

```bash
P=$(gcloud config get-value project)
gcloud iam service-accounts create uitho-aoba-scan-test
gcloud projects add-iam-policy-binding $P --role=roles/viewer --condition=None \
  --member=serviceAccount:uitho-aoba-scan-test@$P.iam.gserviceaccount.com
python read_findings.py $SUB 60
```

```text
+  0秒  cloudresourcemanager.googleapis.com/Project  （プロジェクトの番号）  前の状態=PRESENT
1 件
```

### 設定の誤りを探す

**作るファイル：** `gcp/12-sec/05-detect/scan.py`・`results.yml`

<!-- design:gcp/12-sec/05-detect/scan.py -->
**`scan.py`の設計**

1. `firewall_findings(resources)`：`search-all-resources`（`versionedResources`付き）の結果から。入る向きで、無効でなく、送り元に`0.0.0.0/0`か`::/0`があるもの。
    - 22番（tcp・sctp）→ `OPEN_SSH_PORT`、3389番（tcp・udp）→ `OPEN_RDP_PORT`。どちらも急ぎ「高」
    - 例外（ICMP・tcp:22・tcp:443・tcp:3389・udp:3389・sctp:22）以外のポート → `OPEN_FIREWALL`。急ぎ「中」
    - ポートの指定は`"22"`のほか、`"8000-8100"`のような範囲や、指定なし（全部）もある
2. `iam_findings(policies)`：基本ロールのメンバー1人ずつ → `PRIMITIVE_ROLES_USED`。オーナー・編集者は「高」、閲覧者は「中」。
3. `public_bucket_findings(policies)`：`allUsers`・`allAuthenticatedUsers` → `PUBLIC_BUCKET_ACL`。「高」。
4. `key_findings(resources)`：`keyType`が`USER_MANAGED`で、無効でない鍵 → `USER_MANAGED_SERVICE_ACCOUNT_KEY`。「中」。
5. `scan(sources, accepted, today)`：全部をまとめる。受け入れたもの（分類・リソース・メンバー・理由・期限）に合い、期限が過ぎていなければ分ける。急ぐ順に並べる。
6. 動かし方：`--data`で練習用のファイル、`--project`で自分のプロジェクト（読むだけ）、`--accepted`で受け入れたもの。受け入れていない「高」があれば、終了コード1。
<!-- /design -->

**`results.yml`：** Security Command Centerを使わなかった理由、作った数とかかった秒数、消した数。フィードが届くまでの秒数（SSHと基本ロール）、絞ったときに届かなかったこと、`scan.py`で見つかったものも書く。

検索は、`gcloud`で次のように呼びます。

```bash title="一般形"
gcloud asset search-all-resources --scope=projects/プロジェクトID [--query="条件"]      # リソースを探す
gcloud asset search-all-iam-policies --scope=projects/プロジェクトID [--query="条件"]   # 権限の設定を探す
```

```bash
gcloud asset search-all-resources --scope=projects/$P \
  --asset-types=compute.googleapis.com/Firewall --read-mask=name,displayName,versionedResources --format=json
gcloud asset search-all-iam-policies --scope=projects/$P \
  --query="roles:(roles/owner OR roles/editor OR roles/viewer)" \
  --asset-types=cloudresourcemanager.googleapis.com/Project --format=json
gcloud asset search-all-iam-policies --scope=projects/$P \
  --query="memberTypes:(allUsers OR allAuthenticatedUsers)" --asset-types=storage.googleapis.com/Bucket --format=json
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-005-H2
cd gcp/12-sec/05-detect
python scan.py --data ../data/detect --accepted ../data/detect/accepted.yml
```

```text
高  OPEN_SSH_PORT                     allow-ssh-anywhere             インターネットから 22番
    → 送り元を IAP の範囲（35.235.240.0/20）や社内のアドレスに絞る。要らなければ消す
高  PRIMITIVE_ROLES_USED              aoba-clinic-prod               serviceAccount:123456789012-compute@developer.gserviceaccount.com に roles/editor
    → 仕事に合った事前定義ロールに替え、基本ロールを外す
（略）
受け入れ済み  PRIMITIVE_ROLES_USED       aoba-clinic-prod               プロジェクトの持ち主。2人目の管理者を決めるまで（院長と合意）
受け入れ済み  OPEN_FIREWALL              allow-admin-range              委託先の管理画面。移行が終わるまで
6 件（受け入れ済み 2 件）
```

自分のプロジェクトでも動かします。この教材のプロジェクトでは、試しに作ったものの他に、既定のネットワークのSSH・RDPと、既定のサービスアカウントの編集者が見つかりました。変えてから約2分のうちに、検索の結果に出ました。

```bash
python scan.py --project $P
```

!!! question "考えてみよう　`CG01-SEC-005-Q1`"

    `scan.py`で、既定のサービスアカウントに「編集者」が付いていると分かりました。桐生さんは「予約のシステムが、このサービスアカウントで動いているかもしれません」と言います。

    - すぐに外すと、何が起きるかもしれませんか。
    - 安全に外すまでの手順を書いてください。

!!! question "考えてみよう　`CG01-SEC-005-Q2`"

    事務長の森さんが言いました。「組織を作って、Security Command Centerを使えば、この`scan.py`は要らないのですか」

    - Security Command Centerを使うと、何が良くなりますか。
    - それでも、自分で決めておくことは何ですか。

## Claudeと答え合わせしよう

```text
CG01-SEC-005-H2
scan.py で見つかったものと accepted.yml を見て、このクリニックで受け入れてよいもの・いけないものを一緒に確かめてください。
```

!!! essential "ここが大事"

    - Security Command Centerは、組織があれば使える。Standardは無料
    - 組織がなくても、Cloud Asset Inventoryの検索で設定の誤りを探し、フィードで危ない変更をすぐ知れる（無料）
    - フィードの条件は、ないフィールドを`has()`で確かめ、前からあったものでは知らせないようにする
    - 直さないものは、理由と期限をつけて受け入れる。期限が来たら見直す

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| あいさつは届くのに、変更が届かない | フィードを作ってから10分たったか。条件で、ないフィールドを読んでいないか（`has()`） |
| あいさつも届かない | サービスエージェントに、トピックへの`roles/pubsub.publisher`を付けたか |
| 持ち主の権限のせいで、IAMを変えるたびに届く | 条件で`prior_asset`と比べ、新しく付いたメンバーだけにしているか |
| `scan.py`に、消したものが出る | 検索の結果は、少し遅れることがある。数分おいてもう一度 |
| `8000-8100`のようなルールが出ない | ポートの範囲を、数の範囲として比べているか |
| 既定のネットワークのルールが出る | このプロジェクトにもとからあるもの。教材では消さない。本番では、使っていなければ消す |

## 片付け

本番のクリニックでは、フィードは消さずに使い続けます。教材では、確かめたらその日のうちに消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec/05-detect
P=$(gcloud config get-value project)
gcloud projects remove-iam-policy-binding $P --role=roles/viewer --condition=None \
  --member=serviceAccount:uitho-aoba-scan-test@$P.iam.gserviceaccount.com
gcloud iam service-accounts delete uitho-aoba-scan-test@$P.iam.gserviceaccount.com
gcloud compute firewall-rules delete uitho-aoba-open-ssh
gcloud compute networks delete uitho-aoba-scan-vpc
terraform -chdir=infra destroy                                     # 8個
gcloud asset feeds list --project=$P                               # 何も出なければ消えた
```

Cloud Asset InventoryのAPIと、サービスエージェントは残ります。どちらも費用はかかりません。

!!! next "次の章"

    次の章は、ネットワークの設計です。VPCの分け方、プライベートな接続、出口の管理を、同じように要件から組み立てます。
