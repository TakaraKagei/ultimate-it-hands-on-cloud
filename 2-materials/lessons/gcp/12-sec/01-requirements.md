---
id: CG01-SEC-001
title: セキュリティの設計：守るデータ・責任の分け方・最小権限
level: クラウド
area: セキュリティとコンプライアンス
required: true
time_min: 150
cost: 無料（手元で設計とプログラムを書く）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Shared responsibilities and shared fate on Google Cloud"
    url: "https://cloud.google.com/architecture/framework/security/shared-responsibility-shared-fate"
  - title: "Use IAM securely（Google Cloud）"
    url: "https://cloud.google.com/iam/docs/using-iam-securely"
  - title: "Best practices for managing service account keys"
    url: "https://cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys"
  - title: "Default encryption at rest（Google Cloud）"
    url: "https://cloud.google.com/docs/security/encryption/default-encryption"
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
| `gcp/12-sec/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/12-sec/data/` | 最初からある（いまのプロジェクトのIAMポリシーと、サービスアカウントの鍵の一覧） |
| `gcp/12-sec/01-requirements/security.yml` | 自分で作る（`CG01-SEC-001-H1`） |
| `gcp/12-sec/01-requirements/review_iam.py` | 自分で作る（`CG01-SEC-001-H2`） |
| `gcp/12-sec/01-requirements/architecture.drawio` | 自分で描く（`CG01-SEC-001-D1`） |

## 案件の場面

!!! case "患者さんの信頼を失うのが、いちばん怖い"

    **院長 青葉先生：** 近くの病院が、ランサムウェアで止まったと聞きました。うちは大丈夫でしょうか。
    **事務長 森さん：** 受付の人が辞めたとき、何を止めればよいか分からなかったんです。
    **委託先 桐生さん：** サービスアカウントの鍵ファイルは3年間変えていません。変えると、サーバーが止まるかもしれないので。
    **先輩 真壁さん：** まず、何を守るのかを決めよう。そのあとで、だれに何を許すか、何を記録するかを決める。

`hearing.md`を読んでから進みます。

## まず想像で構成図を描こう　`CG01-SEC-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/12-sec/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/12-sec/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 患者さんが入れた予約・症状のメモ・保険証の写真が、どこに、どう暗号化されて置かれるか
    - アプリと職員が、仕事に要る分だけの権限でデータに触れる形
    - だれが、いつ、何を見たかの記録と、危ない操作を知らせる仕組み

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. **患者さん**は、予約の画面から**予約アプリ**（Cloud Run）に、名前・症状のメモ・保険証の写真を送る
    2. 予約アプリは、専用のサービスアカウント（仕事に要る分だけ）で動く。予約と症状のメモは**Cloud SQL**に、保険証の写真は**Cloud Storage**に置く。公開は止め、見るときは短い間だけの署名付きURLを使う
    3. データベースのパスワードとSMSのAPIキーは、**Secret Manager**に置き、30日ごとに変える
    4. Cloud SQL・Cloud Storage・Secret Managerは、クリニック専用の**Cloud KMSの鍵**（CMEK）で暗号化する。鍵を管理する人は、暗号化も復号もできない
    5. **受付と医師**は、役割ごとの権限で管理画面を使う。受付は症状のメモを見られない
    6. **Cloud Audit Logs**は、データアクセスも記録し、シンクで**監査ログのバケット**に400日残す。危ない操作は、**ログに基づくアラート**が**セキュリティの管理者**に知らせる

### 確かめる

```bash
cd 1-workspace
python check.py CG01-SEC-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-SEC-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    クラウドのセキュリティは、**貸金庫のある銀行**に似ています。

    - 銀行（Google Cloud）は、建物・金庫室・警備員を用意する
    - 貸金庫の鍵をだれに渡すか、中に何を入れるか、扉を開けたままにしないかは、借りる人（クリニック）が決める
    - 金庫室の出入りの記録は、銀行が付けてくれる。ただし、記録を読んで「おかしい」と気づくのは、借りる人の仕事

    **例えが合わないところ：** 銀行の貸金庫は鍵が1本ですが、クラウドでは「だれが、どの操作を、どのデータに」を細かく決められます。細かく決められるぶん、広く許しすぎる誤りも起きやすくなります。

```mermaid
flowchart TB
  subgraph GC["Google Cloud が守る"]
    DC["データセンター・機器"] --- HV["基盤のソフトウェア"] --- MS["マネージドサービスの中身"]
  end
  subgraph CL["クリニック（使う側）が守る"]
    IAM["だれに何を許すか<br>（IAM）"] --- ENC["暗号化の設定<br>（Cloud KMS）"] --- PUB["公開の設定"]
    SEC["秘密の値<br>（Secret Manager）"] --- LOG["記録を残して見る<br>（Cloud Audit Logs）"]
  end
  GC --- CL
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

Google Cloudは、基盤（建物・機器・基盤のソフトウェア）を守ります。使う側は、データ・権限・設定を守ります。Google Cloudは、安全な既定値やひな形を用意して一緒に守る「運命共有（shared fate）」という言い方もしています。それでも、だれに何を許すかを決めるのは、使う側です。

ヒアリングの「暗号化は、クラウドが勝手にしてくれていると思う」は、半分正しく、半分は確かめていません。Google Cloudは、保存するデータを既定で暗号化します。ただし、その鍵はGoogleが管理するもので、「だれが復号できるか」をクリニックが絞ることはできません。鍵の使い方まで決めたいときは、自分で管理する鍵（Cloud KMSの顧客管理の暗号鍵、CMEK）を使います。

### 3. 最小権限

| いまの作り | 何が困るか | 直し方 |
|---|---|---|
| 委託先と事務長が、プロジェクトのオーナー | なんでもできる。辞めた人を外し忘れると、そのまま残る | 仕事に合う定義済みのロールを、グループに付ける |
| アプリのサービスアカウントに編集者のロール | アプリが乗っ取られると、プロジェクトのほぼすべてを変えられる | 使うサービスと操作のロールだけにする |
| サービスアカウントの鍵ファイルを3年間使っている | 漏れていても気づけない。ファイルを持つだれでも、そのアカウントになれる | 鍵ファイルをやめ、Cloud Runなどにアカウントを付けて動かす |
| 保険証の写真を`allUsers`に公開 | URLを知っただれでも見られる | 公開をやめ、見せるときは期限付きのURL（署名付きURL）にする |

「最小権限」は、仕事に要る操作だけを、要るリソースにだけ許すことです。最初から完璧に絞るのは難しいので、危ない許可をプログラムで見つけ、少しずつ狭めます。

### 4. IAMポリシーの危ない書き方

Google CloudのIAMポリシーは、「ロール」と「メンバー」の組（binding）の集まりです。

| 書き方 | なぜ危ないか |
|---|---|
| メンバーが`allUsers`・`allAuthenticatedUsers` | インターネットのだれでも（Googleアカウントを持つだれでも） |
| `roles/owner`・`roles/editor`（基本ロール） | プロジェクトのほぼすべて。新しいサービスの権限も自動で含まれる |
| サービスアカウントに`roles/editor` | アプリが乗っ取られたときの被害が、プロジェクト全体に広がる |
| `roles/iam.serviceAccountUser`をプロジェクト全体に | プロジェクトのどのサービスアカウントでも使える。強いアカウントになりすませる |
| 利用者が作ったサービスアカウントの鍵（`USER_MANAGED`） | ファイルを持つだれでも、そのアカウントになれる。期限がなく、漏れても気づきにくい |

条件（`condition`）を付けたbindingは、場所や時間を絞れます。`data/iam-policy.json`のバックアップのアカウントは、作るだけのロールを、バックアップの場所だけに条件で絞っています。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>責任共有モデル | クラウドの事業者と使う側で、守る範囲を分ける考え方 |
| <span class="term-star">★</span>最小権限 | 仕事に要る操作だけを、要るリソースにだけ許すこと |
| ☆要配慮個人情報 | 病歴・信条など、不当な差別につながりうるため、特に慎重に扱うと法律で決められた個人情報 |
| ☆CMEK | 顧客管理の暗号鍵。使う側がCloud KMSで作り、だれが使えるかを決める鍵 |
| ☆基本ロール | オーナー・編集者・閲覧者。広すぎるので、仕事に合う定義済みのロールを使う |

## 自分で書いてみよう　`CG01-SEC-001-H1`

**作るファイル：** `gcp/12-sec/01-requirements/security.yml`

<!-- design:gcp/12-sec/01-requirements/security.yml -->
**`security.yml`の設計**

1. `data`：項目ごとに`item`と`class`（`sensitive`・`personal`・`public`）。
2. `threats`：起きたら困ること3つと、`controls`（対策の名前のリスト）。
3. `shared_responsibility`：`cloud`（Google Cloudが守る）と`clinic`（クリニックが守る）。
4. `encryption`：
    - `at_rest`（`customer_managed_key`）、`in_transit`（`tls_only`）
    - `key`：サービス、ローテーション、管理する人（`admins`）と使うもの（`users`）は重ならないように、壊すまでの猶予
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
python check.py CG01-SEC-001-H1
```

## 危ない許可を見つけよう　`CG01-SEC-001-H2`

**作るファイル：** `gcp/12-sec/01-requirements/review_iam.py`

<!-- design:gcp/12-sec/01-requirements/review_iam.py -->
**`review_iam.py`の設計**

1. `review_binding(b)`：1つのbinding（`role`と`members`）を見て、`[(重さ, 決まりの名前, だれ, 説明)]`を返す。
    - `PUBLIC`（high）：メンバーが`allUsers`か`allAuthenticatedUsers`
    - `SA_BASIC_ROLE`（high）：サービスアカウントに`roles/owner`か`roles/editor`
    - `BASIC_ROLE`：人やグループに基本ロール。owner・editorはhigh、viewerはmedium
    - `SA_IMPERSONATION`（medium）：`roles/iam.serviceAccountUser`か`roles/iam.serviceAccountTokenCreator`を、条件なしで
2. `review_policy(policy)`：すべてのbindingを見て、`{what, who, severity, rule, message}`のリストを返す。
3. `review_keys(keys, today, max_days=90)`：`keyType`が`USER_MANAGED`の鍵を見つける。作ってから90日より古ければhigh、新しければmedium。Googleが管理する鍵（`SYSTEM_MANAGED`）は見ない。
4. `main`：ポリシーと鍵の一覧（と、今日の日付）を受け取り、high → mediumの順に出す。highが1つでもあれば、終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/12-sec/01-requirements
python review_iam.py ../data/iam-policy.json ../data/sa-keys.json 2027-09-15
```

```text
high   BASIC_ROLE        user:kiryu@example.com          roles/owner は広すぎる。…
high   BASIC_ROLE        user:mori@example.com           roles/owner は広すぎる。…
high   PUBLIC            allUsers                        roles/storage.objectViewer を、インターネットのだれにでも与えている
high   SA_BASIC_ROLE     serviceAccount:aoba-app@…       アプリのアカウントに roles/editor（プロジェクトのほぼすべて）を与えている
high   USER_MANAGED_KEY  aoba-app@…                      鍵ファイルが 1108 日使われている。…
medium SA_IMPERSONATION  user:kiryu@example.com          roles/iam.serviceAccountUser をプロジェクト全体で与えると、…
high 5 件、medium 1 件
```

本物のプロジェクトでは、次のコマンドで同じ形のファイルを作れます。

```bash
gcloud projects get-iam-policy プロジェクトID --format=json > iam-policy.json
gcloud iam service-accounts keys list --iam-account=アカウント --format=json
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-SEC-001-H2
```

!!! question "考えてみよう　`CG01-SEC-001-Q1`"

    桐生さんは「保険証の写真のURLは長くて当てられないので、公開でも大丈夫です」と言いました。

    - それでも危ない理由を、2つ以上挙げてください。
    - 写真を、決まった人にだけ見せるには、どうしますか。

!!! question "考えてみよう　`CG01-SEC-001-Q2`"

    `review_iam.py`は、`roles/viewer`を付けたグループも medium として見つけます。

    - 受付のグループに`roles/viewer`を付けると、何が見えてしまいますか。代わりに何を付けますか。
    - 道具が見つけたものを、すべて直さなくてよいとき、どう記録しておきますか。

## Claudeと答え合わせしよう

```text
CG01-SEC-001-H1
security.yml を見て、事務長の森さんが保健所に説明するときに足りないところがないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - まず守るデータを分類する。症状のメモは要配慮個人情報
    - 暗号化・公開・権限・記録の設定は、使う側の責任
    - 基本ロールと鍵ファイルをやめ、人ごと・仕事ごとに権限を分ける
    - 広すぎる許可は、道具を組み合わせて見つけ、少しずつ狭める

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `allUsers`が見つからない | メンバーは`allUsers`のまま（`user:`のような前置きがない）。完全に一致で比べる |
| 鍵の日付の読み込みで落ちる | 末尾の`Z`を`+00:00`に変えてから`fromisoformat`で読む |
| 条件付きのbindingまで見つけてしまう | `condition`があるかを確かめる |

!!! next "次のレッスン"

    次は、暗号の鍵と秘密の値です。Cloud KMSで鍵を作り、IAMで「管理する人」と「使うもの」を分けます。Secret Managerで、パスワードを置き換え、変えても止まらない仕組みを作ります。
