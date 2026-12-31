---
id: CG01-WEB-004
title: GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）
level: クラウド
area: 静的サイトを世界に届ける
required: true
time_min: 180
cost: 03を作り直す分（転送ルールが約4円／時間）。Workload Identity連携とIAMは無料
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "OpenID Connect reference（GitHub Docs）"
    url: "https://docs.github.com/en/actions/reference/security/oidc"
  - title: "google-github-actions/auth（README・Security Considerations）"
    url: "https://github.com/google-github-actions/auth"
  - title: "Manage workload identity pools and providers（Google Cloud）"
    url: "https://cloud.google.com/iam/docs/manage-workload-identity-pools-providers"
  - title: "Invalidate cached content（Cloud CDN）"
    url: "https://cloud.google.com/cdn/docs/invalidating-cached-content"
---

# GitHub Actionsから届ける：キーを持たないデプロイ（OIDC）

## このページでできるようになること

- GitHub Actionsが、サービスアカウントの鍵を持たずにGoogle Cloudへログインする仕組み（OIDCとWorkload Identity連携）を説明できる
- 信頼の条件を、「このリポジトリのこのブランチだけ」に絞れる。名前ではなく番号で絞る理由を説明できる
- 配る作業に要る権限だけを、カスタムロールとバケットの役割で渡し、本物の失敗で確かめられる
- 壊れにくい配り方（CSSを先、HTMLをあと、無効化、同時実行の禁止）をワークフローに書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/01-web/site/` | 最初からある（GitHubのリポジトリにコピーする） |
| `gcp/01-web/04-cicd/oidc/` | 自分で作る（`CG01-WEB-004-H1`）：信頼と権限のTerraform |
| `gcp/01-web/04-cicd/site-repo/.github/workflows/deploy.yml` | 自分で作る（`CG01-WEB-004-H2`）：ワークフロー |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 03を作り直す分。転送ルールが約4円／時間。Workload Identityプールとカスタムロールは無料 |
| かかる時間 | 03の`apply`に約1分。ワークフロー1回は約1分 |
| 必要な権限 | 03と同じ。加えて、GitHubで自分のリポジトリを作れること |
| 作るもの | 練習用の**非公開**リポジトリ1つ、Google Cloudに7つ（プール、プロバイダー、カスタムロール、権限の付与） |
| 気をつけること | 信頼の条件を書き忘れると、**GitHubのだれのリポジトリからでも**あなたのクラウドに入れてしまう。チェックに合格してから`apply`する |

!!! mydiagram "今回作るアーキテクチャ"

    01で描いた自分の構成図（`gcp/01-web/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の「職員がファイルを置く」矢印が、**GitHub Actions**からの配信に変わります
    - 図に、GitHub と、キーなしで入るための**Workload Identity連携**を描き足そう。許す権限は、どの矢印の分だけかも書きこもう

## 案件の場面

!!! case "危機管理課の高橋さんからの相談"

    **高橋さん：** 避難所の情報を直すたびに、業者さんにお願いして待つのはつらいです。私たちがGitHubでファイルを直したら、そのまま公開されるようにできませんか。
    **先輩 真壁さん：** できます。ただ、GitHubに「クラウドの鍵」を置くのはやめましょう。漏れたら、だれでもサイトを書き換えられます。鍵を置かずに、その場で短い通行証をもらう仕組みを使います。

## まずイメージをつかもう

!!! analogy "例えると"

    サービスアカウントの鍵（JSONのファイル）は「合鍵」です。一度渡すと、だれが持っていても開けられ、なくしても気づきにくい。
    OIDCは「受付で、社員証を見せて、その日だけの入館証をもらう」方法です。

    - 社員証：GitHubが、ワークフローを動かすたびに発行する身分証（OIDCのトークン）。「どのリポジトリの、どのブランチか」が書いてある
    - 受付：Google CloudのSTS（Security Token Service）。社員証の発行元（GitHub）と中身を確かめる
    - 入館証：1時間ほどで切れる、一時的な認証情報。できることは、渡した役割の分だけ

    **例えが合わないところ：** 受付は人ではなく、あなたが書いた条件（属性の条件）だけで判断します。条件がゆるければ、知らない人にも入館証を出してしまいます。

```mermaid
sequenceDiagram
  participant GH as GitHub Actions
  participant STS as Google STS
  participant C as Cloud Storage・Cloud CDN
  GH->>GH: OIDCトークンを発行<br>(sub = repo:所有者@番号/リポジトリ@番号:ref:refs/heads/main)
  GH->>STS: トークンを渡す
  STS->>STS: 発行元・aud・sub（属性の条件）を確かめる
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

理由は「名前の取り直し」です。リポジトリやユーザーを消すと、同じ名前をほかの人が取れます。名前だけで信頼していると、その人のワークフローが入れてしまいます。番号は使い回されません。実際に作った練習用のリポジトリでも、新しい形でした（Google Cloudのエラーメッセージに出た`sub`で確かめました）。

### 2. プールの入口（属性の条件）と、IAMの両方で絞る

Workload Identityプールのプロバイダーに、**属性の条件**を必ず書きます。`google-github-actions/auth`のREADMEは、条件を書かないプロバイダーを作らないよう強く注意しています。さらに、名前（`repository`）ではなく番号（`repository_id`・`repository_owner_id`）を使うよう勧めています。

権限は、サービスアカウントを通さずに、プールの`principalSet`（このリポジトリの番号を持つトークン）に直接渡します。READMEで「推奨」とされている、Direct Workload Identity Federationという方法です。

### 3. 権限は「配る作業」の分だけ

| 作業 | 渡す役割 |
|---|---|
| ファイルを置く・消す | `roles/storage.objectUser`（このバケットだけ） |
| 一覧・バケットの情報 | `roles/storage.legacyBucketReader`（このバケットだけ） |
| キャッシュの無効化 | カスタムロール（`compute.urlMaps.get`・`compute.urlMaps.invalidateCache`） |

「バケットの情報」は、最初は入れていませんでした。実際に動かすと、`gcloud storage rsync`が最初にバケットの情報を読むため、次のエラーで止まりました（番号は伏せています）。

```text
ERROR: (gcloud.storage.rsync) [principal://iam.googleapis.com/projects/NNN/locations/global/
workloadIdentityPools/uitho-github-xxxx/subject/repo:minato-bousai@1234567/bousai-site@7654321:ref:refs/heads/main]
does not have permission to access b instance [uitho-minato-site-xxxxxx] (or it may not exist):
Caller does not have storage.buckets.get access to the Google Cloud Storage bucket.
```

無効化に定義済みの`roles/compute.loadBalancerAdmin`を使うと、ロードバランサーを作り替えることまでできてしまいます。ドキュメントに書かれた必要な権限は、`compute.urlMaps.get`・`compute.urlMaps.invalidateCache`・`compute.urlMaps.list`です。この中から要るものだけで、カスタムロールを作ります。

### 4. 壊れにくい配り方

- **CSSや画像を先に、HTMLをあとに置く**：HTMLを先に置くと、新しいHTMLが、まだないCSSを指す時間ができる
- <strong>最後に<code>--delete</code></strong>：消したファイルを、バケットからも消す
- **無効化してから終わる**：`gcloud compute url-maps invalidate-cdn-cache`は、既定で無効化が終わるまで待つ
- **同時に走らせない**：`concurrency`で、2つの更新が重なって古いほうがあとから上書きするのを防ぐ。`cancel-in-progress: false`にして、途中で止めない
- **アクションはコミットのハッシュで固定**：`@v6`のようなタグは付け替えられる。固定しないと、他人のコードの変更がそのまま動く

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>OIDC（OpenID Connect） | 「だれか」を証明するトークンを発行・確かめるための標準の仕組み |
| ☆一時的な認証情報 | 期限（1時間など）が来ると使えなくなる鍵。漏れても被害が小さい |
| <span class="term-star">★</span>Workload Identity連携 | Google Cloudで、外のサービス（GitHubなど）のトークンを、Google Cloudの権限に交換する仕組み |
| ☆属性の条件（Attribute condition） | プールのプロバイダーに書く、トークンを受け入れる条件。書かないと、だれのトークンでも入れる |
| ☆カスタムロール | 必要な権限だけを選んで作る、自分専用の役割 |

!!! question "考えてみよう　`CG01-WEB-004-Q1`"

    信頼の条件を次のように書いたとします。それぞれ、だれが入れてしまいますか。どう直せばよいですか。

    1. 属性の条件を`assertion.repository_owner == 'minato-bousai'`だけにした
    2. 属性の条件を`assertion.repository == 'minato-bousai/bousai-site'`にした
    3. 属性の条件を書かず、IAMの`principalSet`だけで絞った

## 自分で書いてみよう　`CG01-WEB-004-H1`

**作るファイル：** `gcp/01-web/04-cicd/oidc/`の6つの`.tf`

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/04-cicd/oidc
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/01-web/04-cicd/oidc
touch {versions,backend,providers,variables,wif,outputs}.tf
```

<!-- design:gcp/01-web/04-cicd/oidc -->
**`oidc/`の設計**

1. `versions.tf`（`google`と`random`）・`providers.tf`：03と同じ形。`backend.tf`の`prefix`は`01-web-oidc`。
2. `variables.tf`：`project_id`・`github_owner_id`・`github_repo_id`・`branch`・`site_bucket`。
3. `wif.tf`：
    - プール（名前の末尾に`random_id`。消してから30日は同じ名前を使えないため）
    - プロバイダーの`attribute_mapping`：`google.subject`と`attribute.repository_id`
    - 同じく`attribute.repository_owner_id`と`attribute.ref`
    - 同じプロバイダーの`attribute_condition`は、所有者の番号・リポジトリの番号・`refs/heads/main`の3つ
    - `principalSet://iam.googleapis.com/<プール>/attribute.repository_id/<番号>`に、バケットの2つの役割を渡す
    - 無効化だけのカスタムロールを、プロジェクトに渡す
4. `outputs.tf`：`workload_identity_provider`（プロバイダーの`name`）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-WEB-004-H1
```

## 自分で書いてみよう　`CG01-WEB-004-H2`

**作るファイル：** `gcp/01-web/04-cicd/site-repo/.github/workflows/deploy.yml`

<!-- design:gcp/01-web/04-cicd/site-repo/.github/workflows/deploy.yml -->
**`deploy.yml`の設計**

1. `on`：`main`への`push`（`site/**`とこのファイルが変わったとき）と、手動実行（`workflow_dispatch`）。
2. `permissions`：`contents: read`と`id-token: write`だけ。
3. `concurrency`：グループを1つにし、`cancel-in-progress: false`。
4. `gcp`のジョブ（`timeout-minutes: 10`）：
    - `actions/checkout`・`google-github-actions/auth`・`setup-gcloud`。どれもコミットのハッシュで固定
    - `auth`には`workload_identity_provider: ${{ vars.GCP_WIF_PROVIDER }}`を渡す
    - `gcloud storage rsync`を2回：`-x '.*\.html$'`でHTMLを除いて先に、次に`--delete-unmatched-destination-objects`
    - `gcloud compute url-maps invalidate-cdn-cache ... --path "/*" --global`
<!-- /design -->

アクションのコミットのハッシュは、次のように調べます（タグがコミットを直接指している場合）。

```bash
gh api repos/google-github-actions/auth/git/ref/tags/v3.1.0 --jq .object.sha
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-WEB-004-H2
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

3. 先に`iam`・`iamcredentials`・`sts`のAPIを有効にし、`oidc/`を`init`・`apply`する（変数は`TF_VAR_...`で渡す）。
4. リポジトリ変数を入れる（秘密ではないので、Secretsではなく変数）。

    ```bash title="一般形"
    gh variable set 変数名 -R 持ち主/リポジトリ -b "値"   # GitHub Actions の変数を登録する
    ```

    ```bash
    R=自分の名前/uitho-bousai-site
    gh variable set GCP_WIF_PROVIDER -R $R -b "$(terraform -chdir=oidc output -raw workload_identity_provider)"
    # GCP_PROJECT_ID・GCP_SITE_BUCKET・GCP_URL_MAP も同じように入れる
    ```

5. `site/`と`.github/`をリポジトリに入れて`push`する。

### 確かめる

実際に動かした結果です（名前と番号は例の値に替えています）。`shelters.html`の「版1」を「版2」に直して`push`しました。

```text
== 前
更新：版1
run exit=0
更新：版2
```

次に、`feature/test`ブランチから手動で動かしました。Google Cloudは入館証を出さず、サイトは版2のままでした。

```text
google-github-actions/auth failed with: failed to generate Google Cloud federated token: ...
     status=400, ... response_message=The given credential is rejected by the attribute condition.
```

権限の付けすぎがないかは、本物の失敗で確かめました。`roles/storage.legacyBucketReader`を外して動かすと、`gcloud storage rsync`は止まりました。出たのは「仕組みを知ろう」の3のエラーです。足りない権限はエラーに出るので、1つずつ足していきます。

!!! question "考えてみよう　`CG01-WEB-004-Q2`"

    高橋さんから「職員がまちがえて`main`に直接`push`したら、すぐ公開されてしまいますね」と言われました。

    - この心配を減らす方法を、GitHubの設定とワークフローの両方から2つ以上挙げてください。
    - そのとき、プロバイダーの属性の条件は、どう変える必要がありますか（ヒント：GitHubの「環境（environment）」を使うと、`sub`の形が変わる）。

## Claudeと答え合わせしよう

```text
CG01-WEB-004-H1
oidc/ の Terraform を見て、信頼の条件と権限に、ゆるいところがないか指摘してください。
```

```text
CG01-WEB-004-H2
deploy.yml を見て、壊れやすいところや、権限の付けすぎがないか指摘してください。
```

!!! essential "ここが大事"

    - サービスアカウントの鍵をGitHubに置かない。Workload Identity連携で、動くたびに短い認証情報をもらう
    - 信頼の条件は「このリポジトリ・このブランチ」にぴったり絞る。名前ではなく番号で
    - 権限は、配る作業の分だけ。カスタムロールと、本物の失敗で確かめる
    - 配る順番（CSS→HTML→無効化）と、同時実行の禁止で、壊れた状態を見せない

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `unable to retrieve an ID token` | `permissions`に`id-token: write`があるか |
| `rejected by the attribute condition` | 番号（`gh api`で調べた値）と、`refs/heads/main`が合っているか |
| `storage.buckets.get`がない | バケットの読み取りの役割（`legacyBucketReader`）を足したか |
| Google Cloudでプールが作れない | 同じ名前のプールを30日以内に消していないか（`--show-deleted`で確かめる） |

## 片付け

作った順の逆に消します。03の片付けは、03の手順どおりです。

```bash
terraform -chdir=oidc destroy
# 03 も destroy する
gh variable list -R $R                 # 変数を消す：gh variable delete 名前 -R $R
```

- Workload Identityプールは、消すと「削除済み」になり、30日後に完全に消えます。カスタムロールも、すぐには完全に消えません。名前の末尾を変えておけば、作り直しても困りません。
- 練習用のリポジトリは、GitHubの画面（Settings → Danger Zone）で消します。`gh repo delete`を使うには、`gh auth refresh -s delete_repo`で権限を足す必要があります。

!!! next "次のレベル"

    01章はここまでです。02章では、注文が集中する「ネットスーパー」を、VPC・ロードバランサー・マネージドインスタンスグループ・Cloud SQLの3層で作ります。CDNだけでは足りない、サーバーとデータのある構成です。
