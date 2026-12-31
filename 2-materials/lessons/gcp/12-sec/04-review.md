---
id: CG01-SEC-004
title: 作る前に止める：terraform planのレビューと直し方
level: クラウド
area: セキュリティとコンプライアンス
required: true
time_min: 120
cost: 無料（terraform plan を手元で動かすだけ。Google Cloud には何も作らない）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "terraform show -json（JSON Output Format）"
    url: "https://developer.hashicorp.com/terraform/internals/json-format"
  - title: "Public access prevention（Cloud Storage）"
    url: "https://cloud.google.com/storage/docs/public-access-prevention"
  - title: "IAM authentication（Cloud SQL for PostgreSQL）"
    url: "https://cloud.google.com/sql/docs/postgres/iam-authentication"
  - title: "Using IAP for TCP forwarding"
    url: "https://cloud.google.com/iap/docs/using-tcp-forwarding"
  - title: "Best practices for managing service account keys"
    url: "https://cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys"
---

# 作る前に止める：terraform planのレビューと直し方

## このページでできるようになること

- `terraform plan`の結果をJSONにして、作る予定の設定を読める
- 公開・暗号化・パスワード・入口・権限・キーの危ない設定を、プログラムで見つけられる
- 見つけたものを直し、もう一度planで確かめられる
- CIで、危ない設定があれば止める仕組みを説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/12-sec/04-review/before/main.tf` | 最初からある（委託先が3年前に書いたTerraform） |
| `gcp/12-sec/04-review/plan-before.json` | 最初からある（`before`のplanの結果） |
| `gcp/12-sec/04-review/review_plan.py` | 自分で作る（`CG01-SEC-004-H1`） |
| `gcp/12-sec/04-review/after/main.tf`・`plan-after.json` | 自分で作る（`CG01-SEC-004-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。`before/main.tf`は、仮のトークン（`access_token = "plan-only"`）でplanが動くようにしてある。**applyはしない** |
| かかる時間 | 約2時間 |
| 必要なもの | Terraform・Python（標準ライブラリだけ） |
| 作るもの | なし |

!!! mydiagram "今回作るアーキテクチャ"

    12章の最初のレッスンで描いた自分の構成図（`gcp/12-sec/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図を Terraform のコードにした計画（plan）を読み、図と違うところを見つけます
    - plan の中で、図にない公開や強すぎる権限を見つけたら、図に赤で書きこもう

## 案件の場面

!!! case "直す前に、どこが危ないか一覧にしてほしい"

    **委託先 桐生さん：** 3年前に書いたTerraformです。動いているので、触るのが怖くて。
    **事務長 森さん：** 来月、新しい委託先に引き継ぎます。危ないところを一覧にしておきたいです。
    **先輩 真壁さん：** 作ってから見つけるより、作る前に止めるほうが安い。planの結果を読んで、危ない設定があればCIで止めよう。

## まずイメージをつかもう

!!! analogy "例えると"

    planのレビューは、**家を建てる前の図面の検査**です。

    - 建ててから「非常口がない」と気づくと、壁を壊すことになる
    - 図面の段階なら、線を引き直すだけで済む
    - 検査の決まりを紙にしておけば、だれが図面を引いても同じように確かめられる

    **例えが合わないところ：** 図面の検査は人が見ますが、planのJSONはプログラムで読めます。決まりをコードにすれば、毎回、数秒で確かめられます。

```mermaid
flowchart LR
  TF["main.tf"] --> P["terraform plan<br>-out=plan.out"]
  P --> J["terraform show -json<br>plan.json"]
  J --> R["review_plan.py"]
  R -- "high が 0 件" --> A["apply してよい"]
  R -- "high が 1 件以上" --> X["止める（終了コード 1）"]
```

## 仕組みを知ろう

### 1. なぜ、planのJSONを読むのか

`.tf`のファイルを文字で探すと、変数やモジュールの中身が分かりません。planのJSONには、**変数を当てはめたあとの、作る予定の値**が入っています。

| JSONの場所 | 入っているもの |
|---|---|
| `planned_values.root_module.resources` | 作る予定のリソースと、その値（`values`） |
| `resource_changes[].change.after_unknown` | applyのときに決まる値（鍵のIDなど）。`true`が入る |

鍵のIDのように、ほかのリソースを作ってから決まる値は、`values`に入らず、`after_unknown`に`true`と入ります。「鍵を指定していない」と間違えないように、両方を見ます。

### 2. 委託先のTerraformの危ないところ

| リソース | 書き方 | なぜ危ないか |
|---|---|---|
| 写真のバケット | 公開アクセスの防止なし、`allUsers`に`objectViewer` | だれでも保険証の写真を見られる |
| データベース | 外のIPアドレス、`0.0.0.0/0`からの接続を許す | インターネットのどこからでもつなげる |
| データベースの利用者 | パスワードを直接書く | パスワードがGitと状態ファイルに残る |
| 入口 | 22番（SSH）を`0.0.0.0/0`に | 世界中からログインを試される |
| アプリの権限 | プロジェクト全体に`roles/editor` | 乗っ取られると、ほとんど何でもできる |
| サービスアカウントのキー | キーを作る | 長く使える秘密。漏れても気づきにくい |

### 3. 直し方

1. バケット：公開アクセスの防止、均一なバケットレベルのアクセス、自分の鍵（CMEK）。`allUsers`の権限は消す
2. データベース：
    - 外のIPアドレスを持たせず（`ipv4_enabled = false`）、VPCの中だけでつなぐ
    - TLSを必須に（`ssl_mode = "ENCRYPTED_ONLY"`）
    - パスワードではなく、サービスアカウントでの**IAMのデータベース認証**（フラグ`cloudsql.iam_authentication`）
3. 入口：443番だけ。管理のSSHは、IAPの範囲（`35.235.240.0/20`）からだけ
4. アプリの権限：写真のバケットの`objectUser`と、`cloudsql.client`だけ。キーは作らず、サービスに付けて使う

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>シフトレフト | 確かめる作業を、作る前（左側）に寄せること |
| ☆planのJSON | `terraform show -json`で出す、作る予定の設定。プログラムで読める |
| ☆IAMのデータベース認証 | パスワードの代わりに、IAMの認証でデータベースにログインする仕組み |
| ☆IAPのTCP転送 | 外のIPアドレスを持たないサーバーに、IAPを通してSSHでつなぐ仕組み |

## 自分で書いてみよう　`CG01-SEC-004-H1`

まず、planの結果を自分でも作ってみます。

```bash title="一般形"
terraform show -json 計画のファイル   # plan -out で保存した計画を、JSON で表示する
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec/04-review/before
terraform init -backend=false
terraform plan -out=plan.out           # Plan: 8 to add
terraform show -json plan.out > ../plan-before.json
```

**作るファイル：** `gcp/12-sec/04-review/review_plan.py`

<!-- design:gcp/12-sec/04-review/review_plan.py -->
**`review_plan.py`の設計**

1. `resources(plan)`：`planned_values`から`{アドレス: (種類, 値)}`を作る。
2. `unknown(plan)`：`resource_changes`から`{アドレス: after_unknown}`を作る。
3. `review(plan)`：リソースの種類ごとに見る。
    - `google_storage_bucket`：
        - 公開アクセスの防止が`enforced`でない → `NO_PUBLIC_ACCESS_PREVENTION`（high）
        - 均一なアクセスでない → `NO_UNIFORM_ACCESS`（medium）
        - 鍵の指定が、`values`と`after_unknown`のどちらにもない → `NO_CMEK`（medium）
    - `_iam_member`・`_iam_binding`：`allUsers`・`allAuthenticatedUsers` → `PUBLIC_IAM`（high）。`member`（文字列）と`members`（リスト）の両方を見る
    - `google_project_iam_*`で`roles/owner`・`roles/editor` → `BASIC_ROLE`（high）
    - `google_service_account_key` → `SA_KEY`（high）
    - `google_sql_database_instance`：外のIPアドレスがあり、`0.0.0.0/0`を許す → `DB_PUBLIC`（high）
    - `google_sql_user`にパスワード → `HARDCODED_SECRET`（high）
    - `google_compute_firewall`：`0.0.0.0/0`から、22・3389・5432・3306番を含む → `OPEN_ADMIN_PORT`（high）。`ports`を書かないと、すべての番号が開く
    - high → medium、アドレスの順に並べる
4. `main`：表にして出す。highが1つでもあれば、終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec/04-review
python review_plan.py plan-before.json; echo "exit=$?"
```

```text
high   OPEN_ADMIN_PORT              google_compute_firewall.ssh                 SSH（22）をインターネットのだれにでも開けている
high   BASIC_ROLE                   google_project_iam_member.app               プロジェクト全体に roles/editor を付けている
high   SA_KEY                       google_service_account_key.app              サービスアカウントのキー（長く使える秘密）を作っている
high   DB_PUBLIC                    google_sql_database_instance.reservations   データベースに、インターネットのどこからでもつなげる
high   HARDCODED_SECRET             google_sql_user.app                         パスワードをコードに書いている（IAM のデータベース認証などに任せる）
high   NO_PUBLIC_ACCESS_PREVENTION  google_storage_bucket.photos                公開アクセスの防止（public_access_prevention = enforced）がない
high   PUBLIC_IAM                   google_storage_bucket_iam_member.public     roles/storage.objectViewer を allUsers / allAuthenticatedUsers に付けている
medium NO_CMEK                      google_storage_bucket.photos                自分で管理する鍵（CMEK）で暗号化していない
medium NO_UNIFORM_ACCESS            google_storage_bucket.photos                均一なバケットレベルのアクセスでない（オブジェクトごとの ACL が使える）
high 7 件、medium 2 件
exit=1
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-004-H1
```

## 設計で使うTerraformの書き方を小さく試そう

**これから何をするか：** このあと`after/main.tf`で、レビューで見つかった問題を直した設定を書きます。サービスアカウントのメールアドレスから、名前の部分を作って使います。

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 後ろの決まった文字を取り除く（`trimsuffix`） | `after/main.tf`で、メールアドレスから`.gserviceaccount.com`を取り除く |

この設計で初めて使う書き方を、先に手元で試します。クラウドには何も作りません。

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/12-sec
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/try/12-sec
```

**目的：** サービスアカウントのメールアドレスは長く、後ろの`.gserviceaccount.com`はどれも同じです。決まった後ろの部分を取り除いて、短い名前にします。

`trimsuffix(文字列, 後ろ)`は、文字列の後ろが決まった文字なら、それを取り除きます（11章の`trimprefix`の、後ろ版です）。設計では、サービスアカウントのメールアドレスから、後ろの`.gserviceaccount.com`を取り除いた名前を作ります。

```console
$ terraform console
> trimsuffix("uitho-app@my-project.iam.gserviceaccount.com", ".gserviceaccount.com")
"uitho-app@my-project.iam"
> exit
```

## 直して、もう一度確かめよう　`CG01-SEC-004-H2`

**作るファイル：** `gcp/12-sec/04-review/after/main.tf`・`plan-after.json`

<!-- design:gcp/12-sec/04-review/after/main.tf -->
**`after/main.tf`の設計**

1. `terraform`と`provider`のブロックは、`before`と同じ（planだけ動くように）。
2. キーリングと鍵を足す（`rotation_period`）。
3. 写真のバケット：均一なアクセス、公開アクセスの防止、`default_kms_key_name`。`allUsers`の権限は消す。
4. データベース：
    - VPC（`google_compute_network`）を足し、`ipv4_enabled = false`と`private_network`
    - `ssl_mode = "ENCRYPTED_ONLY"`、フラグ`cloudsql.iam_authentication`を`on`
    - 利用者は`type = "CLOUD_IAM_SERVICE_ACCOUNT"`（パスワードなし）
5. 入口：443番だけのルールと、IAPの範囲からの22番のルール。
6. アプリ：キーは作らない。写真のバケットの`objectUser`と、プロジェクトの`cloudsql.client`だけ。
7. リソースを消して直すのではなく、**設定を直す**（写真のバケット・データベース・利用者・サービスアカウントのアドレスは`before`と同じに）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec/04-review/after
terraform init -backend=false
terraform plan -out=plan.out           # Plan: 11 to add
terraform show -json plan.out > plan-after.json
python ../review_plan.py plan-after.json; echo "exit=$?"
```

```text
high 0 件、medium 0 件
exit=0
```

最初は、鍵を指定したのに`NO_CMEK`が出ました。鍵のIDはapplyのときに決まるので、`values`に入っていなかったからです。`after_unknown`も見るように直すと、消えました。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-004-H2
```

### CIに入れる

GitHub Actionsなどで、pull requestのたびに次を動かせば、highのある変更はマージの前に止まります。

```bash
terraform plan -out=plan.out
terraform show -json plan.out > plan.json
python review_plan.py plan.json        # high があれば終了コード 1 で、ジョブが失敗する
```

自分で書いた決まりのほかに、Checkov・Trivy・tflintのような道具もあります。組織の決まり（組織のポリシーの`storage.publicAccessPrevention`など）で、そもそも作れなくする方法もあります。

!!! question "考えてみよう　`CG01-SEC-004-Q1`"

    桐生さんは「本番は手で直したので、Terraformは古いままです」と言いました。

    - planのレビューだけでは見つけられないものは何ですか。
    - それを見つけるには、何を組み合わせますか（03で使ったものも思い出してください）。

!!! question "考えてみよう　`CG01-SEC-004-Q2`"

    新しい委託先から「急ぎの修正で、どうしても22番を開けたい。CIが止めるので、チェックを外してほしい」と頼まれました。

    - どう答えますか。
    - 例外を認めるなら、どんな条件と記録を付けますか。

## Claudeと答え合わせしよう

```text
CG01-SEC-004-H1
review_plan.py を見て、見逃している危ない書き方がないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - 作ってから見つけるより、作る前（plan）に止めるほうが安い
    - `.tf`の文字ではなく、planのJSONを読む。applyで決まる値は`after_unknown`に入る
    - 公開・暗号化・パスワード・入口・権限・キーを、まず決まりにする
    - highがあれば終了コード1にして、CIで止める

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| planで認証のエラーになる | `provider`に仮の`access_token`を書いたか。`data`のブロックはGoogle Cloudに問い合わせるので使わない |
| 鍵を指定したのに`NO_CMEK`が出る | `after_unknown`も見ているか |
| `_iam_binding`の公開を見逃す | `members`（リスト）も見ているか |
| `ports`のないルールを見逃す | `ports`がなければ、すべての番号が開く |

## 片付け

Google Cloudには何も作っていません。`before`と`after`にできた`.terraform/`と`plan.out`は、消してかまいません（Gitの管理から外してあります）。

!!! next "次のレッスン・次の章"

    任意の[05](05-detect.md)では、Cloud Asset Inventoryで、設定の誤りと強すぎる権限に気づく仕組みを試せます。

    次の章は、ネットワークの設計です。VPCの分け方、プライベートな接続、出口の管理を、同じように要件から組み立てます。
