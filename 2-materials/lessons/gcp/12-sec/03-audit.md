---
id: CG01-SEC-003
title: 記録と検知：データアクセスの監査ログ・ログバケット・ログに基づくアラート
level: クラウド
area: セキュリティとコンプライアンス
required: true
time_min: 150
cost: 約1円（ログは毎月50GiBまで無料。30日を超えて残す分は、1GiBで月$0.01）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Enable Data Access audit logs"
    url: "https://cloud.google.com/logging/docs/audit/configure-data-access"
  - title: "Configure log-based alerting policies"
    url: "https://cloud.google.com/logging/docs/alerting/log-based-alerts"
  - title: "Routing and storage overview（Cloud Logging）"
    url: "https://cloud.google.com/logging/docs/routing/overview"
  - title: "Google Cloud Observability pricing"
    url: "https://cloud.google.com/logging/pricing"
  - title: "Security Command Center pricing"
    url: "https://cloud.google.com/security-command-center/pricing"
---

# 記録と検知：データアクセスの監査ログ・ログバケット・ログに基づくアラート

## このページでできるようになること

- データアクセスの監査ログで、だれが、どの写真を見たかを記録できる
- 監査ログを、決めた日数だけ残すログバケットに集められる
- 鍵の無効化やバケットの権限の変更を、ログに基づくアラートで知れる
- 記録から、だれが写真を見たかをプログラムで出せる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/12-sec/02-kms/` | 02で作ったもの（写真のバケットと鍵）を使う |
| `gcp/12-sec/03-audit/infra/` | 自分で作る（`CG01-SEC-003-H1`） |
| `gcp/12-sec/03-audit/who_viewed.py`・`results.yml` | 自分で作る（`CG01-SEC-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約1円。ログは毎月50GiBまで無料。データアクセスの監査ログを有効にすると、ログの量が増える |
| かかる時間 | 書くのに約1時間、確かめるのに約1時間（アラートは、作ってすぐには届かなかった） |
| 必要なもの | 02の環境（作ったまま）。gcloud・Terraform・Python（標準ライブラリだけ） |
| 作るもの | 監査ログの設定（3つのサービス）、ログバケット、シンク、アラートのポリシー2つ、Pub/Subのトピック。ラベル`project=uitho-cloud` |

!!! warning "監査ログの設定は、プロジェクト全体に効く"

    `google_project_iam_audit_config`は、プロジェクトのIAMポリシーの一部を、サービスごとに丸ごと置き換えます。すでに設定があるプロジェクトでは、先に`gcloud projects get-iam-policy`で`auditConfigs`を確かめます。この教材のプロジェクトは、空でした。

!!! mydiagram "今回作るアーキテクチャ"

    12章の最初のレッスンで描いた自分の構成図（`gcp/12-sec/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の下の段（監査ログの設定・ログバケット・シンク・アラート）です
    - 図に、どの操作を、どのくらいで、だれに知らせるかを書きこもう

## 案件の場面

!!! case "だれが見たか、あとから答えられますか"

    **院長 青葉先生：** 患者さんから「私の保険証の写真を、だれが見ましたか」と聞かれたら、答えられますか。
    **委託先 桐生さん：** 管理の操作は、もともと記録されているはずです。読んだ記録は……分かりません。
    **先輩 真壁さん：** 読んだ記録は、自分で有効にしないと残らない。それと、鍵を止めるとか、バケットの権限を変えるとか、起きたらすぐ知りたい操作を決めておこう。

## まずイメージをつかもう

!!! analogy "例えると"

    監査ログは、**カルテ庫の入退室の記録簿**です。ログに基づくアラートは、**特定の扉が開いたら鳴るブザー**です。

    - 「扉の鍵を替えた」（管理の操作）は、いつも記録される
    - 「棚のカルテを読んだ」（データアクセス）は、記録簿を置くと決めた棚だけ記録される
    - ブザーは、「開いたらすぐ知りたい」扉にだけ付ける

    **例えが合わないところ：** 紙の記録簿は1冊ですが、Cloud Loggingでは、記録をシンクで振り分け、保存する日数の違うバケットに入れられます。

```mermaid
flowchart LR
  OP["人・アプリの操作"] --> AL["監査ログ<br>管理アクティビティ（いつも）<br>データアクセス（有効にした分）"]
  AL --> DEF["_Default バケット（30日）"]
  AL -- "シンク" --> LB["あおばの監査ログのバケット（400日）"]
  AL -- "ログに基づくアラート" --> AP["アラートのポリシー"]
  AP --> PS["Pub/Sub（通知）"]
  LB --> W["who_viewed.py<br>だれが写真を見たか"]
```

## 仕組みを知ろう

### 1. 監査ログの種類

| 種類 | 例 | 既定で記録されるか |
|---|---|---|
| 管理アクティビティ | バケットの権限を変える、鍵の版を無効にする | いつも記録される（止められない） |
| データアクセス | 写真を読む、秘密の値を読む、鍵で復号する | 記録されない（BigQueryの一部を除く）。サービスごとに有効にする |

この教材では、Cloud Storage・Cloud KMS・Secret Managerの`DATA_READ`と`DATA_WRITE`を有効にします。

### 2. 記録を残す場所

- ログは、まず`_Default`バケットに入る（既定30日）
- **シンク**で監査ログを選び、**ログバケット**（400日）にも入れる。30日を超えて残す分は、1GiBで月$0.01
- ログバケットを**ロック**すると、決めた日数が過ぎるまで、だれも消せなくなる。教材ではロックしない

### 3. 危ない操作を、すぐ知る

**ログに基づくアラート**は、ログのフィルタに合う記録が来たら、インシデントを作って知らせます。

| ポリシー | 操作（`methodName`） | 対象 |
|---|---|---|
| 鍵の版の無効化・破棄 | `DestroyCryptoKeyVersion`・`UpdateCryptoKeyVersion`・`SetIamPolicy` | 02の鍵 |
| 写真のバケットの権限の変更 | `storage.setIamPermissions` | 写真のバケット |

- `label_extractors`で、だれがしたか（`principalEmail`）を通知に入れる
- `notification_rate_limit`で、通知の間隔を決める（この教材のTerraformでは指定した）
- インシデントが開いているあいだは、同じポリシーで新しい通知が来ない。`auto_close`で閉じる時間を決める

### 必須のレッスンで有効にしないもの

| サービス | 何をするか | 扱い |
|---|---|---|
| Security Command Center | 設定の誤りや、怪しい動きを見つけてまとめる | 使うには組織が要る。任意の[05](05-detect.md)で、Cloud Asset Inventoryを使って同じ考え方の仕組みを作る |
| ログバケットのロック | 決めた日数まで、記録を消せなくする | この教材では使わない。ロックすると、教材のあとで消せなくなる |

本番のクリニックでは、組織を作ってSecurity Command CenterのStandardを有効にし、見つかったものを月に1回見ることを勧めます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>監査ログ | だれが、いつ、何をしたかの記録。あとから説明するために残す |
| <span class="term-star">★</span>データアクセスの監査ログ | データを読んだり書いたりした記録。既定では記録されない |
| ☆シンク | ログを選んで、ほかの場所（ログバケットなど）に送る設定 |
| ☆ログバケット | Cloud Loggingの中で、ログを決めた日数だけ残す入れ物 |
| ☆ログに基づくアラート | 決めたログが来たら知らせる、Cloud Monitoringのアラート |

## 自分で書いてみよう　`CG01-SEC-003-H1`

**作るファイル：** `gcp/12-sec/03-audit/infra/`

<!-- design:gcp/12-sec/03-audit/infra/ -->
**`infra/`の設計**

1. 基本のファイル：02と同じ。`backend.tf`のプレフィックスは`12-sec/audit`。
2. `variables.tf`：プロジェクト、名前の頭、写真のバケット、鍵（どちらも02の出力）、記録を残す日数（400）。
3. `audit.tf`：
    - `google_project_iam_audit_config`：3つのサービス（`for_each`）に`DATA_READ`と`DATA_WRITE`
    - ログバケット：名前にランダムな文字、`retention_days`、`locked = false`
    - シンク：監査ログ（`logName:"cloudaudit.googleapis.com"`）のうち、写真のバケット・鍵・秘密の値・`SetIamPolicy`のもの
4. `detect.tf`：
    - Pub/Subのトピックとサブスクリプション、通知先（`type = "pubsub"`）
    - Cloud Monitoringのサービスエージェントに`roles/pubsub.publisher`（11章と同じ）
    - アラートのポリシー2つ（`for_each`）：`condition_matched_log`のフィルタ、`label_extractors`（だれが・何を）
    - 通知の間隔（`notification_rate_limit`）と、閉じる時間（`auto_close`）
    - 出力：ログバケット、サブスクリプション
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-003-H1
cd gcp/12-sec/03-audit/infra
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
cat > terraform.tfvars <<EOF
project_id    = "$(gcloud config get-value project)"
photos_bucket = "$(terraform -chdir=../../02-kms/infra output -raw bucket)"
key           = "$(terraform -chdir=../../02-kms/infra output -raw key)"
EOF
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply                      # 12個
```

## 記録を読んで確かめよう　`CG01-SEC-003-H2`

### だれが写真を見たか

02の`verify.py`をもう一度動かすか、受付・自分・署名付きURL・名前なしで写真を読みます。数分後に、ログバケットに入ります。

<!-- design:gcp/12-sec/03-audit/who_viewed.py -->
**`who_viewed.py`の設計**

1. `who(auth)`：`authenticationInfo`から、読める名前を作る。
    - サービスアカウントは`sa:名前`、人は`user:名前`（`@`の前）
    - `principalEmail`がなければ`anonymous`
2. `views(entries, bucket)`：写真のバケットの`storage.objects.get`だけを取り出し、時刻の順に並べる。`time`・`who`・`object`・`ok`（`status.code`が0か）・`code`。
3. `summary(views)`：だれが、何枚の写真を、何回見たか。断られた回数も。
4. `load(log_bucket, bucket, hours)`：ログバケットから読む。`gcloud logging read`に`--bucket`・`--location`・`--view=_AllLogs`を付ける。
5. `main`：1件ずつと、まとめを出す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec/03-audit
python who_viewed.py $(terraform -chdir=infra output -raw log_bucket) $(terraform -chdir=../02-kms/infra output -raw bucket) 1
```

```text
2026-12-24T12:14:56  OK     sa:uitho-aoba-viewer        photos/test-….txt
2026-12-24T12:14:58  OK     user:you                    photos/test-….txt
2026-12-24T12:14:59  OK     sa:uitho-aoba-app           photos/test-….txt
2026-12-24T12:15:00  OK     sa:uitho-aoba-app           photos/test-….txt
2026-12-24T12:15:00  DENIED anonymous                   photos/test-….txt
sa:uitho-aoba-viewer: 写真 1 枚、見た 2 回、断られた 0 回
sa:uitho-aoba-app: 写真 1 枚、見た 3 回、断られた 0 回
anonymous: 写真 1 枚、見た 0 回、断られた 1 回
```

読み方です。

- 署名付きURLで見たときは、URLを作ったアプリのサービスアカウントとして記録されました。だれに見せたかは、アプリの側でも残します
- `gcloud storage sign-url`は、URLを作るときにオブジェクトがあるかを確かめるので、その読み取りも記録に残りました
- 期限切れの署名付きURLは、記録に出ませんでした
- シンクを作って数分のうちの記録は、一部しかログバケットに入っていませんでした（`_Default`には残っていました）

### 鍵の使用と、なりすまし

```bash
gcloud logging read 'logName:"cloudaudit.googleapis.com%2Fdata_access" AND protoPayload.serviceName="cloudkms.googleapis.com"' \
  --freshness=1h --limit=5 --format="value(timestamp,protoPayload.methodName,protoPayload.authenticationInfo.principalEmail)"
```

写真を読むたびに、鍵の`Decrypt`が記録されました。名前は、読んだ人ではなく**Cloud Storageのサービスエージェント**です。だれが読んだかは、Cloud Storageの記録で見ます。サービスアカウントになりすました記録（`GenerateAccessToken`・`SignBlob`）は、なりすました人の名前で残りました。

### 危ない操作を起こす

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec
BK=$(terraform -chdir=02-kms/infra output -raw bucket)
VW=$(terraform -chdir=02-kms/infra output -raw viewer_sa)
gcloud storage buckets add-iam-policy-binding gs://$BK --member=serviceAccount:$VW --role=roles/storage.legacyBucketReader
gcloud pubsub subscriptions pull uitho-aoba-security-alerts-read --auto-ack --limit=10 --format=json
```

この教材では、アラートのポリシーを作ってから15分以内に2回試しましたが、通知は届きませんでした（フィルタは、`gcloud logging read`でログに合うことを確かめました）。作ってから約33分後に試すと、約1分で届きました。作ってすぐに届かないときは、時間をおいて試します。試したあとは、付けた権限を外します（`remove-iam-policy-binding`）。

結果を`results.yml`にまとめます。

<!-- design:gcp/12-sec/03-audit/results.yml -->
**`results.yml`の設計**

1. `data_access`：有効にしたサービス、鍵の`Decrypt`がだれの名前で残ったか（`kms_decrypt_by`）、なりすましや断られたものが残ったか。
2. `who_viewed`：`who_viewed.py`のまとめ（`who`・`ok`・`denied`）のリスト。
3. `alerts`：ルール、届かなかったこと、届くまでの秒数。
4. `not_enabled_in_this_course`：有効にしなかったものと理由。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-003-H2
```

!!! question "考えてみよう　`CG01-SEC-003-Q1`"

    桐生さんは「念のため、すべてのサービスのデータアクセスの監査ログを有効にしましょう」と言いました。

    - そうすると、何が困りますか（費用だけでなく）。
    - このクリニックでは、何を記録し、何を記録しないことにしますか。

!!! question "考えてみよう　`CG01-SEC-003-Q2`"

    夜中の2時に、「鍵の版の無効化・破棄」の通知が届きました。

    - 最初の30分で、何をしますか。順に書いてください。
    - 鍵の版の破棄を、すぐではなく予約にしていることは、ここでどう役に立ちますか。

## Claudeと答え合わせしよう

```text
CG01-SEC-003-H2
results.yml を見て、患者さんに「だれが写真を見たか」を答えるときに、足りない記録がないか一緒に確かめてください。
```

!!! essential "ここが大事"

    - 管理の操作はいつも記録される。読んだ記録（データアクセス）は、守るデータのサービスだけ有効にする
    - 監査ログは、シンクで長く残すバケットに集める
    - すぐ知りたい操作は少なく選び、ログに基づくアラートで知らせる。作ってすぐは届かないことがある
    - 鍵の使用はサービスエージェントの名前で残る。だれが読んだかは、データの記録で見る

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `who_viewed.py`が何も出さない | データアクセスの監査ログを有効にしたか。`--bucket`・`--location`・`--view=_AllLogs`を付けたか |
| アラートが届かない | フィルタが`gcloud logging read`で合うか。通知先のトピックの権限。作ってすぐなら時間をおく |
| 2回目の操作で通知が来ない | 前のインシデントが開いたままではないか（`auto_close`） |
| ほかの監査ログの設定が消えた | `google_project_iam_audit_config`はサービスごとに丸ごと置き換える。先に今の設定を確かめる |

## 片付け

03と02の両方を、この順に消します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
terraform -chdir=03-audit/infra destroy
terraform -chdir=02-kms/infra destroy -var "project_id=$(gcloud config get-value project)"
gcloud projects get-iam-policy $(gcloud config get-value project) --format="value(auditConfigs)"   # 空に戻った
```

!!! next "次のレッスン"

    次は、Terraformのレビューです。委託先が書いた危ない設定を、作る前（`terraform plan`）に見つけ、直します。
