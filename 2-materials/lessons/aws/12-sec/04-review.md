---
id: CA01-SEC-004
title: 作る前に止める：terraform planのレビューと直し方
level: クラウド
area: セキュリティとコンプライアンス
required: true
time_min: 120
cost: 無料（terraform plan を手元で動かすだけ。AWS には何も作らない）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "terraform show -json（JSON Output Format）"
    url: "https://developer.hashicorp.com/terraform/internals/json-format"
  - title: "Blocking public access to your Amazon S3 storage"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/access-control-block-public-access.html"
  - title: "Password management with Amazon RDS and AWS Secrets Manager"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html"
  - title: "AWS Systems Manager Session Manager"
    url: "https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager.html"
---

# 作る前に止める：terraform planのレビューと直し方

## このページでできるようになること

- `terraform plan`の結果をJSONにして、作る予定の設定を読める
- 公開・暗号化・パスワード・入口・権限の危ない設定を、プログラムで見つけられる
- 見つけたものを直し、もう一度planで確かめられる
- CIで、危ない設定があれば止める仕組みを説明できる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/12-sec/04-review/before/main.tf` | 最初からある（委託先が3年前に書いたTerraform） |
| `aws/12-sec/04-review/plan-before.json` | 最初からある（`before`のplanの結果） |
| `aws/12-sec/04-review/review_plan.py` | 自分で作る（`CA01-SEC-004-H1`） |
| `aws/12-sec/04-review/after/main.tf`・`plan-after.json` | 自分で作る（`CA01-SEC-004-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 無料。`before/main.tf`は、認証情報なしでplanが動くようにしてある（`skip_credentials_validation`など）。**applyはしない** |
| かかる時間 | 約2時間 |
| 必要なもの | Terraform・Python（標準ライブラリだけ） |
| 作るもの | なし |

!!! mydiagram "今回作るアーキテクチャ"

    12章の最初のレッスンで描いた自分の構成図（`aws/12-sec/01-requirements/architecture.drawio`）を開いて、横に置こう。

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
    - 検査の決まり（建築基準）を紙にしておけば、だれが図面を引いても同じように確かめられる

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

| JSONの場所 | 入っているもの | 使い方 |
|---|---|---|
| `planned_values.root_module.resources` | 作る予定のリソースと、その値（`values`） | 設定の値を見る |
| `configuration.root_module.resources` | 書いたままの設定と、参照（`references`） | どのリソースが、どのバケットを指しているかを見る |

S3のパブリックアクセスのブロックは、バケットとは別のリソースです。名前（`bucket`）は、作るまで決まらないことがあるので、**参照**でつなぎます。

### 2. 委託先のTerraformの危ないところ

| リソース | 書き方 | なぜ危ないか |
|---|---|---|
| 写真のバケット | ブロックを4つとも`false`、`Principal = "*"`の読み取り | だれでも保険証の写真を見られる |
| バックアップのバケット | ブロックがない | 設定を1つ間違えると公開される |
| データベース | `publicly_accessible = true`、暗号化なし、パスワードを直接書く | インターネットからつながる。パスワードがGitに残る |
| 入口 | 22番（SSH）を`0.0.0.0/0`に | 世界中からログインを試される |
| アプリの権限 | `Action = "*"` | 乗っ取られると、なんでもできる |

### 3. 直し方

1. バケット：ブロックを4つとも`true`、自分の鍵（KMS）で暗号化、`DenyNonTLS`
2. データベース：
    - `publicly_accessible = false`、`storage_encrypted = true`
    - `manage_master_user_password = true`：パスワードはRDSが作り、Secrets Managerに置き、変える
3. 入口：443番だけ。サーバーに入るときは、入ってくる通信の入口を開けずに済むSession Managerを使う
4. アプリの権限：使うバケットと鍵の、使う操作だけ

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>シフトレフト | 確かめる作業を、作る前（左側）に寄せること |
| ☆planのJSON | `terraform show -json`で出す、作る予定の設定。プログラムで読める |
| ☆Session Manager | 入口を開けずに、サーバーに入れるAWSの仕組み |

## 自分で書いてみよう　`CA01-SEC-004-H1`

まず、planの結果を自分でも作ってみます。

```bash title="一般形"
terraform show -json 計画のファイル   # plan -out で保存した計画を、JSON で表示する
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/04-review/before
terraform init -backend=false
terraform plan -out=plan.out           # Plan: 7 to add
terraform show -json plan.out > ../plan-before.json
```

**作るファイル：** `aws/12-sec/04-review/review_plan.py`

<!-- design:aws/12-sec/04-review/review_plan.py -->
**`review_plan.py`の設計**

1. `resources(plan)`：`planned_values`から`{アドレス: (種類, 値)}`を作る。
2. `bucket_links(plan, 種類)`：`configuration`の参照から、その種類のリソースがどのバケット（`aws_s3_bucket.名前`）を指しているかを集める。
3. `check_policy_doc(doc)`：ポリシーのJSONの`Allow`だけを見る。`Deny`は守るための書き方なので見ない。
    - `IAM_ADMIN`（high）：`Action`に`*`
    - `PUBLIC_POLICY`（high）：`Principal`が`*`で、`Condition`がない
4. `review(plan)`：リソースの種類ごとに見る。
    - `aws_s3_bucket`：ブロックがない → `NO_PUBLIC_ACCESS_BLOCK`（high）。KMSの暗号化がない → `NO_CMK`（medium）
    - `aws_s3_bucket_public_access_block`：`false`のものがある → `PUBLIC_ACCESS_ALLOWED`（high）
    - バケットポリシー・IAMのポリシー：`check_policy_doc`
    - `aws_security_group`：`0.0.0.0/0`で、22・3389・5432・3306番を含む範囲 → `OPEN_ADMIN_PORT`（high）
    - `aws_db_instance`：`DB_PUBLIC`・`DB_UNENCRYPTED`・`HARDCODED_SECRET`（どれもhigh）
    - high → medium、アドレスの順に並べる
5. `main`：表にして出す。highが1つでもあれば、終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/04-review
python review_plan.py plan-before.json; echo "exit=$?"
```

```text
high   DB_PUBLIC               aws_db_instance.reservations              データベースに、インターネットからつなげる
high   DB_UNENCRYPTED          aws_db_instance.reservations              データベースの保存を暗号化していない
high   HARDCODED_SECRET        aws_db_instance.reservations              パスワードをコードに書いている（Secrets Manager に任せる）
high   IAM_ADMIN               aws_iam_policy.app                        すべての操作を許している
high   NO_PUBLIC_ACCESS_BLOCK  aws_s3_bucket.backup                      パブリックアクセスのブロックがない
high   PUBLIC_POLICY           aws_s3_bucket_policy.photos               だれにでも許している（Principal が *）
high   PUBLIC_ACCESS_ALLOWED   aws_s3_bucket_public_access_block.photos  block_public_acls, … が false
high   OPEN_ADMIN_PORT         aws_security_group.app                    SSH（22）をインターネットのだれにでも開けている
medium NO_CMK                  aws_s3_bucket.backup                      自分で管理する鍵（KMS）で暗号化していない（既定の SSE-S3 のまま）
medium NO_CMK                  aws_s3_bucket.photos                      自分で管理する鍵（KMS）で暗号化していない（既定の SSE-S3 のまま）
high 8 件、medium 2 件
exit=1
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-004-H1
```

## 直して、もう一度確かめよう　`CA01-SEC-004-H2`

**作るファイル：** `aws/12-sec/04-review/after/main.tf`・`plan-after.json`

<!-- design:aws/12-sec/04-review/after/main.tf -->
**`after/main.tf`の設計**

1. `terraform`と`provider`のブロックは、`before`と同じ（planだけ動くように）。
2. KMSの鍵を1つ足す（自動ローテーション、削除まで30日）。
3. 写真とバックアップのバケット：ブロックを4つとも`true`、自分の鍵とバケットキーで暗号化。写真のバケットポリシーは`DenyNonTLS`だけにする（公開の文は消す）。
4. データベース：
    - `manage_master_user_password = true`（`password`は消す）
    - `publicly_accessible = false`、`storage_encrypted = true`、`kms_key_id`
5. 入口：443番だけにする。
6. アプリの権限：写真の`GetObject`・`PutObject`（`photos/*`）と、鍵の`GenerateDataKey`・`Decrypt`だけ。
7. リソースを消して直すのではなく、**設定を直す**（アドレスは`before`と同じに）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/04-review/after
terraform init -backend=false
terraform plan -out=plan.out           # Plan: 11 to add
terraform show -json plan.out > plan-after.json
python ../review_plan.py plan-after.json; echo "exit=$?"
```

```text
high 0 件、medium 0 件
exit=0
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-004-H2
```

### CIに入れる

GitHub Actionsなどで、pull requestのたびに次を動かせば、highのある変更はマージの前に止まります。

```bash
terraform plan -out=plan.out
terraform show -json plan.out > plan.json
python review_plan.py plan.json        # high があれば終了コード 1 で、ジョブが失敗する
```

自分で書いた決まりのほかに、Checkov・Trivy・tflintのような道具もあります。道具ごとに見つけるものが違うので、自分のシステムで特に守りたい決まり（このクリニックなら「写真のバケットは公開しない」）は、自分のテストでも確かめます。

!!! question "考えてみよう　`CA01-SEC-004-Q1`"

    桐生さんは「本番は手で直したので、Terraformは古いままです」と言いました。

    - planのレビューだけでは見つけられないものは何ですか。
    - それを見つけるには、何を組み合わせますか（03で使ったものも思い出してください）。

!!! question "考えてみよう　`CA01-SEC-004-Q2`"

    新しい委託先から「急ぎの修正で、どうしても22番を開けたい。CIが止めるので、チェックを外してほしい」と頼まれました。

    - どう答えますか。
    - 例外を認めるなら、どんな条件と記録を付けますか。

## Claudeと答え合わせしよう

```text
CA01-SEC-004-H1
review_plan.py を見て、見逃している危ない書き方がないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - 作ってから見つけるより、作る前（plan）に止めるほうが安い
    - `.tf`の文字ではなく、planのJSON（変数を当てはめたあとの値）を読む
    - 公開・暗号化・パスワード・入口・権限の5つを、まず決まりにする
    - highがあれば終了コード1にして、CIで止める

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| planで認証のエラーになる | `provider`に`skip_credentials_validation`などを付けたか。`data`のブロックはAWSに問い合わせるので使わない |
| ブロックがあるのに`NO_PUBLIC_ACCESS_BLOCK`が出る | `values`の`bucket`ではなく、`configuration`の参照で見ているか |
| `DenyNonTLS`まで`PUBLIC_POLICY`になる | `Effect`が`Allow`のものだけを見ているか |
| `after`のplanで`password`が残る | `manage_master_user_password = true`にしたら、`password`は書かない |

## 片付け

AWSには何も作っていません。`before`と`after`にできた`.terraform/`と`plan.out`は、消してかまいません（Gitの管理から外してあります）。

!!! next "次のレッスン・次の章"

    任意の[05](05-detect.md)では、GuardDutyとAWS Configで、怪しい動きと設定の誤りに気づく仕組みを試せます。

    次の章は、ネットワークの設計です。VPCの分け方、プライベートな接続、出口の管理を、同じように要件から組み立てます。
