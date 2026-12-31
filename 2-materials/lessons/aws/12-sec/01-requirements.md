---
id: CA01-SEC-001
title: セキュリティの設計：守るデータ・責任の分け方・最小権限
level: クラウド
area: セキュリティとコンプライアンス
required: true
time_min: 150
cost: 無料（手元で設計とプログラムを書く。IAM Access Analyzer のポリシーの検証は無料）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Shared Responsibility Model（AWS）"
    url: "https://aws.amazon.com/compliance/shared-responsibility-model/"
  - title: "Security best practices in IAM"
    url: "https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html"
  - title: "IAM Access Analyzer policy validation"
    url: "https://docs.aws.amazon.com/IAM/latest/UserGuide/access-analyzer-policy-validation.html"
  - title: "個人情報保護委員会：個人情報の保護に関する法律についてのガイドライン（通則編）"
    url: "https://www.ppc.go.jp/personalinfo/legal/guidelines_tsusoku/"
  - title: "厚生労働省：医療情報システムの安全管理に関するガイドライン"
    url: "https://www.mhlw.go.jp/stf/shingi/0000516275_00006.html"
---

# セキュリティの設計：守るデータ・責任の分け方・最小権限

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 守るデータを分類し、いちばん慎重に扱うもの（要配慮個人情報）を見分けられる
- 責任共有モデルで、クラウドが守るところと、使う側が守るところを分けられる
- 暗号化・秘密の値・権限・記録・検知を、1つの設計にまとめられる
- IAMポリシーの広すぎる許可を、プログラムで見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/12-sec/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `aws/12-sec/data/policies/` | 最初からある（いま使っているIAMポリシー5つ） |
| `aws/12-sec/01-requirements/security.yml` | 自分で作る（`CA01-SEC-001-H1`） |
| `aws/12-sec/01-requirements/review_iam.py` | 自分で作る（`CA01-SEC-001-H2`） |
| `aws/12-sec/01-requirements/architecture.drawio` | 自分で描く（`CA01-SEC-001-D1`） |

## 案件の場面

!!! case "患者さんの信頼を失うのが、いちばん怖い"

    **院長 青葉先生：** 近くの病院が、ランサムウェアで止まったと聞きました。うちは大丈夫でしょうか。
    **事務長 森さん：** 受付の人が辞めたとき、何を止めればよいか分からなかったんです。
    **委託先 桐生さん：** アクセスキーは3年間変えていません。変えると、サーバーが止まるかもしれないので。
    **先輩 真壁さん：** まず、何を守るのかを決めよう。そのあとで、だれに何を許すか、何を記録するかを決める。

`hearing.md`を読んでから進みます。

## まず想像で構成図を描こう　`CA01-SEC-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `aws/12-sec/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「AWS」と検索し、「AWS 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py aws/12-sec/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、AWSの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 患者さんが入れた予約・症状のメモ・保険証の写真が、どこに、どう暗号化されて置かれるか
    - アプリと職員が、仕事に要る分だけの権限でデータに触れる形
    - だれが、いつ、何を見たかの記録と、危ない操作を知らせる仕組み

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. **患者さん**は、予約の画面から**予約アプリ**に、名前・症状のメモ・保険証の写真を送る
    2. 予約アプリは、アプリのロール（仕事に要る分だけ）で動く。予約と症状のメモは**DynamoDB**に、保険証の写真は**S3**に置く。S3は公開せず、見るときは短い間だけの署名付きURLを使う
    3. データベースのパスワードとSMSのAPIキーは、**Secrets Manager**に置き、30日ごとに変える
    4. DynamoDB・S3・Secrets Managerは、クリニック専用の**KMSの鍵**で暗号化する。鍵を管理する人は、復号できない
    5. **受付と医師**は、役割ごとのロールで管理画面を使う。受付は症状のメモを見られない
    6. **CloudTrail**は、だれが何をしたかを、**記録のバケット**に400日残す。鍵の削除の予約やバケットの公開は、**EventBridge**が**セキュリティの管理者**に知らせる

### 確かめる

```bash
cd 1-workspace
python check.py CA01-SEC-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CA01-SEC-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    クラウドのセキュリティは、**貸金庫のある銀行**に似ています。

    - 銀行（クラウド）は、建物・金庫室・警備員を用意する
    - 貸金庫の鍵をだれに渡すか、中に何を入れるか、扉を開けたままにしないかは、借りる人（クリニック）が決める
    - 金庫室の出入りの記録は、銀行が付けてくれる。ただし、記録を読んで「おかしい」と気づくのは、借りる人の仕事

    **例えが合わないところ：** 銀行の貸金庫は鍵が1本ですが、クラウドでは「だれが、どの操作を、どのデータに」を細かく決められます。細かく決められるぶん、広く許しすぎる誤りも起きやすくなります。

```mermaid
flowchart TB
  subgraph AWS["AWS が守る"]
    DC["データセンター・機器"] --- HV["仮想化の基盤"] --- MS["マネージドサービスの中身"]
  end
  subgraph CL["クリニック（使う側）が守る"]
    IAM["だれに何を許すか<br>（IAM）"] --- ENC["暗号化の設定<br>（KMS）"] --- PUB["公開の設定"]
    SEC["秘密の値<br>（Secrets Manager）"] --- LOG["記録を残して見る<br>（CloudTrail）"]
  end
  AWS --- CL
```

## 仕組みを知ろう

### 1. 守るデータを分類する

| 分類 | このシステムでは | 扱い方 |
|---|---|---|
| 要配慮個人情報（sensitive） | 症状のメモ、保険証の写真 | 見られる人をいちばん絞る。読んだ記録を残す |
| 個人情報（personal） | 名前・生年月日・電話番号・メールアドレス | 仕事に要る人だけが見る |
| 公開してよい（public） | 診療時間・医師の名前 | だれが見てもよい |

症状のメモは病歴にあたり、個人情報保護法の**要配慮個人情報**です。集めるときや、ほかの人へ渡すときは、原則として本人の同意が要るなど、ふつうの個人情報より厳しく決められています。医療情報を扱うシステムには、厚生労働省の「医療情報システムの安全管理に関するガイドライン」もあります。この教材は法律の解説ではないので、実際の案件では、原文と専門家の意見で確かめます。

### 2. 責任共有モデル

AWSは「クラウド**の**セキュリティ」（建物・機器・基盤）を守ります。使う側は「クラウド**の中の**セキュリティ」（データ・権限・設定）を守ります。

ヒアリングの「暗号化は、クラウドが勝手にしてくれていると思う」は、半分正しく、半分は確かめていません。S3は今、保存するデータを既定で暗号化します。ただし、その鍵はAWSが管理するもので、「だれが復号できるか」をクリニックが絞ることはできません。鍵の使い方まで決めたいときは、自分で管理する鍵（KMSのカスタマー管理キー）を使います。

### 3. 最小権限

| いまの作り | 何が困るか | 直し方 |
|---|---|---|
| 全員で1つの利用者（管理者の権限） | だれがしたか分からない。1人が辞めると全員の鍵を変えることになる | 人ごとに利用者（またはSSO）を分け、グループで権限を付ける |
| アクセスキーを3年間使っている | 漏れていても気づけない。漏れたら、なんでもできる | サーバーにはロールを付け、一時的な認証情報にする。人はMFA |
| アプリに`s3:*`をすべてのバケットに | アプリが乗っ取られると、バックアップまで消される | 使うバケットと操作だけに絞る |

「最小権限」は、仕事に要る操作だけを、要るリソースにだけ許すことです。最初から完璧に絞るのは難しいので、広すぎる許可をプログラムで見つけ、少しずつ狭めます。

### 4. IAMポリシーの危ない書き方

| 書き方 | なぜ危ないか |
|---|---|
| `"Action": "*"` | すべての操作。管理者と同じ |
| `"Action": "s3:*"`と`"Resource": "*"` | S3のすべてのバケットの、すべての操作（削除も公開も） |
| `"NotAction": "iam:*"`と`Allow` | 「IAM以外はすべて許す」。新しいサービスも自動で許される |
| `"Action": "iam:PassRole"`と`"Resource": "*"` | どのロールでもサービスに渡せる。管理者のロールを渡して、権限を広げられる |

AWSには、ポリシーを検証するIAM Access Analyzerがあります。この教材で`data/policies`を検証すると、`iam:PassRole`と`"Action": "*"`は警告されましたが、`s3:*`と`NotAction`は警告されませんでした。道具ごとに見つけるものが違うので、組み合わせて使います。

```bash title="一般形"
aws accessanalyzer validate-policy --policy-type IDENTITY_POLICY --policy-document file://ファイル   # ポリシーの書き方を検証する
```

```bash
aws accessanalyzer validate-policy --policy-type IDENTITY_POLICY \
  --policy-document file://data/policies/deploy.json \
  --query "findings[].[findingType,issueCode]" --output text
```

```text
SECURITY_WARNING  PASS_ROLE_WITH_STAR_IN_RESOURCE
```

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>責任共有モデル | クラウドの事業者と使う側で、守る範囲を分ける考え方 |
| <span class="term-star">★</span>最小権限 | 仕事に要る操作だけを、要るリソースにだけ許すこと |
| ☆要配慮個人情報 | 病歴・信条など、不当な差別につながりうるため、特に慎重に扱うと法律で決められた個人情報 |
| ☆カスタマー管理キー | 使う側が作り、だれが使えるかを決める暗号の鍵（KMS） |
| ☆IAM Access Analyzer | ポリシーの検証や、外から見えるリソースの発見をするAWSの仕組み |

## 自分で書いてみよう　`CA01-SEC-001-H1`

**作るファイル：** `aws/12-sec/01-requirements/security.yml`

<!-- design:aws/12-sec/01-requirements/security.yml -->
**`security.yml`の設計**

1. `data`：項目ごとに`item`と`class`（`sensitive`・`personal`・`public`）。
2. `threats`：起きたら困ること3つと、`controls`（対策の名前のリスト）。
3. `shared_responsibility`：`cloud`（AWSが守る）と`clinic`（クリニックが守る）。
4. `encryption`：
    - `at_rest`（`customer_managed_key`）、`in_transit`（`tls_only`）
    - `key`：サービス、ローテーション、管理する人（`admins`）と使うもの（`users`）は重ならないように、削除までの猶予
5. `secrets`：サービス、秘密の値の一覧（`db_password`など）、変える間隔、置かない場所。
6. `access`：
    - `no_shared_users`・`mfa_for_humans`・`short_lived_credentials`
    - `roles`：受付・医師・委託先・セキュリティの管理者ごとに、`can`と`cannot`
    - `offboarding`：人が辞めたときにすること
7. `audit`：記録するもの、サービス、残す日数（365日以上）、書き換えから守る方法。
8. `detection`：すぐに知らせること（3つ以上）。
9. `not_doing`：今回しないことと理由。`budget_yen_per_month`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-001-H1
```

## 広すぎる許可を見つけよう　`CA01-SEC-001-H2`

**作るファイル：** `aws/12-sec/01-requirements/review_iam.py`

<!-- design:aws/12-sec/01-requirements/review_iam.py -->
**`review_iam.py`の設計**

1. `review_statement(st)`：1つのStatementを見て、`[(重さ, 決まりの名前, 説明)]`を返す。`Deny`は見ない。
    - `ADMIN`（high）：`Action`に`*`
    - `NOT_ACTION`（high）：`NotAction`がある
    - `SERVICE_WILDCARD`：`s3:*`のような操作。`Resource`が`*`ならhigh、絞っていればmedium
    - `PASSROLE_ANY`（high）：`iam:PassRole`を`Resource: *`に
    - `WRITE_ANY_RESOURCE`（medium）：`Put`・`Delete`・`Create`などで始まる操作を`Resource: *`に
    - `Action`と`Resource`は、文字列のこともリストのこともある
2. `review(policy, name)`：ポリシーのすべてのStatementを見て、`{file, sid, severity, rule, message}`のリストを返す。
3. `review_dir(folder)`：フォルダの`*.json`をすべて見て、high → mediumの順に並べる。
4. `main`：結果を表にして出す。highが1つでもあれば、終了コード1（CIで止められるように）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/12-sec/01-requirements
python review_iam.py ../data/policies
```

```text
high   SERVICE_WILDCARD    app-server.json     Photos        s3:*：サービスのすべての操作を許している
high   PASSROLE_ANY        deploy.json         PassAnyRole   どのロールでも渡せる。強いロールを渡して、権限を広げられる
high   NOT_ACTION          reception.json      NotIam        NotAction と Allow の組み合わせは、書いていない操作をすべて許す
high   ADMIN               shared-admin.json   Everything    すべての操作を許している（管理者と同じ）
medium WRITE_ANY_RESOURCE  app-server.json     Logs          logs:CreateLogStream, logs:PutLogEvents：書き込みの操作を、すべてのリソースに許している
high 4 件、medium 1 件
```

`backup.json`は、操作（`s3:PutObject`）もリソース（バックアップの場所）も絞れているので、何も出ません。これが目指す形です。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-SEC-001-H2
```

!!! question "考えてみよう　`CA01-SEC-001-Q1`"

    桐生さんは「保険証の写真のURLは長くて当てられないので、公開でも大丈夫です」と言いました。

    - それでも危ない理由を、2つ以上挙げてください。
    - 写真を、決まった人にだけ見せるには、どうしますか。

!!! question "考えてみよう　`CA01-SEC-001-Q2`"

    `review_iam.py`の`WRITE_ANY_RESOURCE`は、`logs:PutLogEvents`を`Resource: *`に許しているものも見つけます。

    - これは、本当に直すべきですか。直すなら、どう書きますか。
    - 道具が見つけたものを、すべて直さなくてよいとき、どう記録しておきますか。

## Claudeと答え合わせしよう

```text
CA01-SEC-001-H1
security.yml を見て、事務長の森さんが保健所に説明するときに足りないところがないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - まず守るデータを分類する。症状のメモは要配慮個人情報
    - 暗号化・公開・権限・記録の設定は、使う側の責任
    - 共有の利用者と長く使う鍵をやめ、人ごと・仕事ごとに権限を分ける
    - 広すぎる許可は、道具を組み合わせて見つけ、少しずつ狭める

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Action`が文字列のときに落ちる | 文字列ならリストに包む（`as_list`） |
| `Deny`の`*`まで見つけてしまう | `Effect`が`Allow`のものだけ見る |
| `validate-policy`がエラーになる | `--policy-type IDENTITY_POLICY`を付けているか。`file://`のあとのパス |

!!! next "次のレッスン"

    次は、暗号の鍵と秘密の値です。KMSで鍵を作り、鍵のポリシーで「管理する人」と「使うもの」を分けます。Secrets Managerで、データベースのパスワードを置き換え、変えても止まらない仕組みを作ります。
