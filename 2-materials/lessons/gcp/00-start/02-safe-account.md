---
id: CG01-START-002
title: 安全な練習環境を作る
level: クラウド
area: クラウド特化の始め方
required: true
time_min: 90
cost: 無料（予算の知らせ・プロジェクト・タグは無料）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Create, edit, or delete budgets and budget alerts（Google Cloud）"
    url: "https://cloud.google.com/billing/docs/how-to/budgets"
  - title: "Manage spend cap budgets（Google Cloud）"
    url: "https://cloud.google.com/billing/docs/how-to/budgets-spend-caps"
  - title: "Creating and managing projects（Google Cloud）"
    url: "https://cloud.google.com/resource-manager/docs/creating-managing-projects"
  - title: "Best practices for managing service account keys（Google Cloud）"
    url: "https://cloud.google.com/iam/docs/best-practices-for-managing-service-account-keys"
---

# 安全な練習環境を作る

## このページでできるようになること

- 使いすぎを知らせる**予算**を、練習用のプロジェクトに設定できる
- 自分のGoogleアカウントを2段階認証で守り、サービスアカウントの鍵を作らずに作業できる
- 練習用の**プロジェクト**を分け、作るものに**ラベル**を付ける理由を説明できる
- 設定ができているかを、コマンドで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/00-start/02-safe-account/guardrails.sh` | 自分で作る（`CG01-START-002-H1`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 0円（予算の知らせ、プロジェクト、ラベルは無料） |
| 必要な権限 | 請求先アカウントの管理者（自分で作った請求先アカウントなら、自分） |
| 作るもの | 練習用のプロジェクト1つ、予算1つ |

!!! warning "アカウントの作成と支払いの情報は、自分で"

    Google Cloudで請求先アカウントを作るときは、クレジットカードの登録が必要です。登録は自分で行い、カードの番号やパスワードを、ファイルやAIとの会話に書かないでください。

## 案件の場面

!!! case "入社2日目　練習用の環境"

    **先輩 真壁さん：** お客さまの環境に触る前に、自分の練習用の環境を作ろう。クラウドは、作るのが簡単なぶん、消し忘れも簡単なんだ。
    **PM 小野寺さん：** 前に、試しに作ったサーバーを消し忘れて、月末に何万円も請求が来た人がいたの。だから、最初に「使いすぎたら知らせる仕組み」と「何を作ったか分かる印」を用意してね。

## まずイメージをつかもう

!!! analogy "例えると"

    練習用の環境は、**子ども用のプリペイドではない、ふつうのクレジットカード**に似ています。使ったぶんだけ、あとから請求が来ます。

    - 予算の知らせ：「今月、1万円を超えたらメールして」と、カード会社に頼んでおくこと
    - ラベル：買ったものに「練習用」のシールを貼っておくこと。月末に、シールの付いたものだけ集計できる
    - プロジェクト：練習用の財布を別に分けること。財布ごと捨てれば、中身も残らない

    **例えが合わないところ：** カード会社の知らせと同じで、ふつうの予算の知らせは**使うのを止めません**。知らせを見て、止めるのは自分です。

```mermaid
flowchart LR
  U["練習で作る<br>印：project=uitho-cloud"] --> B["請求<br>（使ったぶん）"]
  B --> W{"予算を超えそう？"}
  W -->|"はい"| M["メールが届く"]
  M --> S["自分で確かめて<br>消す・止める"]
  W -->|"いいえ"| U
```

## 仕組みを知ろう

### 1. 自分のアカウントを守り、長く使える鍵を作らない

Google Cloudには、何でもできる特別な「アカウントの持ち主」はいません。プロジェクトを作った自分のGoogleアカウントに、**オーナー**（何でもできる役割）が付きます。そこで、次のことを守ります。

- 自分のGoogleアカウントに、**2段階認証**を付ける
- **サービスアカウントの鍵**（JSONのファイル）を作らない。漏れると、だれでもその権限で操作できてしまう
- コマンドを使うときは、`gcloud auth login`でログインする。ログインで得られる鍵は、短い時間で切れる

Googleのドキュメントでも、サービスアカウントの鍵はできるだけ使わず、ほかの方法（ログインや、Workload Identity連携）を使うよう勧めています。

!!! info "初級・中級の復習"

    中級の「[IAMと最小権限](https://takarakagei.github.io/ultimate-it-hands-on-intermediate/intermediate/09-cloud/02-iam/)」で、必要な権限だけを渡す考え方を学びました。練習用の環境では、まず「オーナーを持つ人を少なくし、漏れると困る鍵を作らない」ことから始めます。

### 2. 予算の知らせを付ける

| 項目 | 予算とアラート |
|---|---|
| 場所 | 「お支払い」の「予算とアラート」 |
| 範囲 | 請求先アカウント全体、またはプロジェクト・サービス・ラベル |
| 料金 | 無料 |
| 止まるか | ふつうの予算は止まらない（知らせだけ） |
| 知らせの種類 | 実際の費用と、月末の予測の両方に、割合（50%・90%・100%など）で付けられる |

Google Cloudには、超えたら止める**使用上限の予算**（spend cap budget）もあります。ただし、使えるのは一部のサービス（Gemini API、Vertex AI、Cloud Run、Cloud Run functions）だけです。1つの予算で対象にできるのは、1つのプロジェクトの1つのサービスです。止まるのは新しい利用だけで、置いたままのディスクなどの費用はかかり続けます。このコースでは、知らせの予算を基本にし、使用上限は08章・09章（機械学習・生成AI）で使います。

### 3. Google Cloudは、練習用のプロジェクトを分ける

Google Cloudでは、リソースは必ず**プロジェクト**の中に作ります。練習用のプロジェクトを1つ作ってその中だけで作業すれば、ほかのプロジェクトを触らずにすみます。最後にプロジェクトごと消すこともできます。

### 4. 印（ラベル）を決める

このコースでは、作るものすべてに、次の印を付けます。

- ラベル `project` = `uitho-cloud`（プロジェクトにも、中に作るものにも付ける）
- 名前の頭に `uitho-` を付ける

印があれば、「消し忘れはないか」「このコースでいくら使ったか」を、印で探して集計できます。請求のデータには、ラベルごとの費用も出てきます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>プロジェクト（Project） | Google Cloudで、リソースを入れる入れ物。権限・請求・APIの有効化の単位になる |
| <span class="term-star">★</span>予算アラート（Budget alert） | 費用が決めた金額を超えそう・超えたときに届く知らせ。使うのは止めない |
| <span class="term-star">★</span>ラベル（Label） | リソースに付ける「キー＝値」の印。探す・集計するのに使う |
| ☆サービスアカウントの鍵（Service account key） | プログラムが使う人（サービスアカウント）の、期限のない鍵。漏れると危ないので作らない |
| ☆使用上限の予算（Spend cap budget） | 超えたら、一部のサービスの新しい利用を止める予算 |

!!! question "考えてみよう　`CG01-START-002-Q1`"

    予算の知らせは、費用が予算を超えても、リソースを止めません。

    - 知らせが届いてから、あなたが気づいて止めるまでの間にも、費用はかかり続けます。どんなリソースだと、この間の費用が大きくなりますか。
    - 知らせだけに頼らずに、費用の事故を防ぐ方法を、2つ考えてください。

## 手を動かそう

### コンソールで設定する

1. Googleアカウントの「セキュリティ」で、2段階認証を有効にする
2. プロジェクトの選択 →「新しいプロジェクト」で、練習用のプロジェクトを作る（例：`uitho-cloud-` に数字や英字を足したID）
3. 「IAMと管理」→「ラベル」で、`project` = `uitho-cloud` を付ける
4. 「お支払い」→「予算とアラート」→「予算を作成」で、対象を練習用のプロジェクトだけにし、金額（例：500円）と、50%・90%・100%の知らせを設定する
5. 「APIとサービス」で、「Cloud Billing Budget API」を有効にする（次のスクリプトで予算を読むため）

```mermaid
flowchart LR
  G0["2段階認証<br>鍵を作らない"] --> G1["練習用プロジェクト"] --> G2["ラベル"] --> G3["予算と知らせ"] --> C["guardrails.sh で確かめる"]
```

## 自分で書いてみよう　`CG01-START-002-H1`

設定ができているかを、**読むだけ**のコマンドで確かめるスクリプトを書きます。何も作らないので、費用はかかりません。

**作るファイル：** `gcp/00-start/02-safe-account/guardrails.sh`

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/00-start/02-safe-account
touch guardrails.sh && chmod +x guardrails.sh
```

<!-- design:gcp/00-start/02-safe-account/guardrails.sh -->
**`guardrails.sh`の設計**

1. `gcloud auth list`で、いまログインしている人を表示する（サービスアカウントではなく、自分のアカウントであること）。
2. `gcloud projects describe`で、練習用のプロジェクトとラベルを表示する（`--format`に`labels`を入れる）。
3. `gcloud projects get-iam-policy`で、オーナー（`roles/owner`）を持つ人を表示する。`--flatten="bindings[].members"`と`--filter="bindings.role:roles/owner"`を使う。
4. `gcloud iam service-accounts list`で、サービスアカウントの一覧を表示する。それぞれについて、`gcloud iam service-accounts keys list --managed-by=user`で、自分で作った鍵がないことを確かめる。
5. `gcloud billing budgets list --billing-account=...`で、予算を表示する。
6. 請求先アカウントのIDとプロジェクトのIDは、ファイルに書かない。環境変数（`BILLING_ACCOUNT`・`PROJECT_ID`）で渡す。
7. 作る・変えるコマンド（`create`・`update`・`delete`など）は入れない。
<!-- /design -->

書けたら、動作確認をします（ここではファイルの中身だけを確かめます）。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-START-002-H1
```

合格したら、本物のクラウドで実行します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/00-start/02-safe-account
BILLING_ACCOUNT=自分の請求先アカウントID PROJECT_ID=自分のプロジェクトID ./guardrails.sh
```

実際に実行した結果です（IDは伏せています）。

```text
== いまログインしている人（自分のアカウントがよい）
ACTIVE  ACCOUNT
*       you@example.com
== 練習用のプロジェクトとラベル
uitho-cloud-xxxxxx    firebase=enabled;firebase-core=disabled;project=uitho-cloud
== オーナーを持つ人（少ないほどよい）
user:you@example.com
== 自分で作ったサービスアカウントの鍵（何も出ないのがよい）
== 予算
DISPLAY_NAME                   UNITS  CURRENCY_CODE
uitho-cloud 月500円            500    JPY
¥1,000 1 か月の予算のアラート  1000   JPY
```

- `firebase=…`のラベルは、04章でIdentity Platformを使ったときに、Google Cloudが自動で付けたものです
- 予算は2つ出ています。請求先アカウント全体の予算（1,000円）と、練習用のプロジェクトだけの予算（500円）です。両方あると、「このプロジェクトだけで使いすぎ」と「全体で使いすぎ」の両方に気づけます

!!! question "考えてみよう　`CG01-START-002-Q2`"

    このコースでは、練習用のプロジェクトを分けたうえで、ラベル（印）も付けています。

    - プロジェクト（入れ物）で分ける方法と、ラベル（印）だけで分ける方法では、消し忘れや、ほかのリソースを間違えて消す危険に、どんな違いがありますか。
    - 会社でGoogle Cloudを使うときは、組織（Organization）とフォルダの下に、本番・開発・部署ごとのプロジェクトを並べることが多いです。それはなぜだと思いますか。

## Claudeと答え合わせしよう

```text
CG01-START-002-H1
guardrails.sh と実行結果を見て、確かめ漏れがないか見てください。
```

!!! essential "ここが大事"

    - 本物のクラウドを使う前に、練習用のプロジェクトを分け、予算の知らせを付ける
    - ふつうの予算の知らせは止めない。知らせを見て止めるのは自分
    - 自分のアカウントに2段階認証を付け、サービスアカウントの鍵は作らない
    - 作るものすべてに印（`project=uitho-cloud`）を付け、名前の頭に`uitho-`を付ける

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `budgets list`で権限のエラー | 請求先アカウントで、「請求先アカウント閲覧者」以上の役割を持っているか |
| `gcloud billing budgets list`でAPIのエラー | 練習用のプロジェクトで「Cloud Billing Budget API」を有効にしたか。有効にした直後は、数分待つ |
| 予算のメールが届かない | 迷惑メールのフォルダ。費用が請求のデータに反映されるまで、1日ほどかかることがある |

## 片付け

このレッスンで作った予算・プロジェクト・ラベルは、クラウド編を続ける間は**残しておきます**。クラウド編を終えるときに、16章の最後で消します。

!!! next "次のレベル"

    次のレッスンでは、gcloudとTerraformをそろえ、印の付いたものを作って消してみます。
