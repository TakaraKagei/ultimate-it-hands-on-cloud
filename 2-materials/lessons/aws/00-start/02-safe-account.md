---
id: CA01-START-002
title: 安全な練習環境を作る
level: クラウド
area: クラウド特化の始め方
required: true
time_min: 90
cost: 無料（予算の知らせ・タグは無料）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Security best practices in IAM（AWS）"
    url: "https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html"
  - title: "AWS account root user（AWS）"
    url: "https://docs.aws.amazon.com/IAM/latest/UserGuide/id_root-user.html"
  - title: "Creating a budget（AWS）"
    url: "https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-create.html"
  - title: "AWS Budgets の料金"
    url: "https://aws.amazon.com/aws-cost-management/aws-budgets/pricing/"
  - title: "Tagging AWS resources"
    url: "https://docs.aws.amazon.com/tag-editor/latest/userguide/tagging.html"
---

# 安全な練習環境を作る

## このページでできるようになること

- 使いすぎを知らせる**予算**を、AWSに設定できる
- ルートユーザー（いちばん強い人）を守り、ふだんは別の人で作業できる
- 練習で作るものに**印**（タグ）を付ける理由を説明できる
- 設定ができているかを、コマンドで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/00-start/02-safe-account/guardrails.sh` | 自分で作る（`CA01-START-002-H1`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 0円（予算の知らせとタグは無料） |
| 必要な権限 | ルートユーザー（最初の設定だけ）と、請求の情報を見られる人 |
| 作るもの | ふだん使う人（IAM Identity Centerのユーザー）1人、予算1つ |

!!! warning "アカウントの作成と支払いの情報は、自分で"

    AWSのアカウントを作るときは、クレジットカードの登録が必要です。登録は自分で行い、カードの番号やパスワードを、ファイルやAIとの会話に書かないでください。

## 案件の場面

!!! case "入社2日目　練習用の環境"

    **先輩 真壁さん：** お客さまの環境に触る前に、自分の練習用の環境を作ろう。クラウドは、作るのが簡単なぶん、消し忘れも簡単なんだ。
    **PM 小野寺さん：** 前に、試しに作ったサーバーを消し忘れて、月末に何万円も請求が来た人がいたの。だから、最初に「使いすぎたら知らせる仕組み」と「何を作ったか分かる印」を用意してね。

## まずイメージをつかもう

!!! analogy "例えると"

    練習用の環境は、**子ども用のプリペイドではない、ふつうのクレジットカード**に似ています。使ったぶんだけ、あとから請求が来ます。

    - 予算の知らせ：「今月、1万円を超えたらメールして」と、カード会社に頼んでおくこと
    - タグ：買ったものに「練習用」のシールを貼っておくこと。月末に、シールの付いたものだけ集計できる
    - ルートユーザー：カードの名義人。ふだんの買い物は、家族カード（別の人）で行う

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

### 1. ルートユーザーを守る

AWSのアカウントを作ったときのメールアドレスとパスワードの人を、**ルートユーザー**と呼びます。何でもできるので、AWSは次のことを勧めています。

- ルートユーザーには、**多要素認証**（MFA）を付ける
- ルートユーザーの**アクセスキー**（コマンド用の鍵）は作らない
- ふだんの作業は、別の人（IAM Identity Centerのユーザーや、IAMユーザー）で行う

AWSのドキュメントでは、人が作業するときは、**一時的な認証情報**（決まった時間で切れる鍵）を使うことを勧めています。IAM Identity Centerを使うと、ログインするたびに一時的な鍵がもらえます。

!!! info "初級・中級の復習"

    中級の「[IAMと最小権限](https://takarakagei.github.io/ultimate-it-hands-on-intermediate/intermediate/09-cloud/02-iam/)」で、必要な権限だけを渡す考え方を学びました。練習用の環境では、まず「強すぎる人を、ふだん使わない」ことから始めます。

### 2. 予算の知らせを付ける

| 項目 | AWS Budgets |
|---|---|
| 場所 | Billing and Cost Management の「予算」 |
| 範囲 | アカウント全体（タグやサービスで絞ることもできる） |
| 料金 | 予算の監視と知らせは無料。「アクション付きの予算」は2つまで無料 |
| 止まるか | 止まらない（知らせだけ） |
| 知らせの種類 | 実際の費用（actual）と、月末の予測（forecasted）の両方に付けられる |

AWSの予算には、超えたときに権限を外す・EC2を止めるなどの**アクション**を付けることもできます。ただし、止められるのは一部のリソースだけで、置いたままのデータなどの費用はかかり続けます。このコースでは、知らせの予算を基本にします。

### 3. 印（タグ）を決める

このコースでは、作るものすべてに、次の印を付けます。

- タグ `project` = `uitho-cloud`
- 名前の頭に `uitho-` を付ける

印があれば、「消し忘れはないか」「このコースでいくら使ったか」を、印で探して集計できます。印で探すには、**Resource Groups Tagging API**（`aws resourcegroupstaggingapi get-resources`）を使います。印を費用の集計に使うには、「コスト配分タグ」として有効にします（有効にしてから集計に出るまで、最大24時間かかります）。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ルートユーザー（Root user） | AWSのアカウントを作った、何でもできる人。MFAを付け、ふだんは使わない |
| <span class="term-star">★</span>予算アラート（Budget alert） | 費用が決めた金額を超えそう・超えたときに届く知らせ。使うのは止めない |
| <span class="term-star">★</span>タグ（Tag） | リソースに付ける「キー＝値」の印。探す・集計する・権限を分けるのに使う |
| ☆コスト配分タグ（Cost allocation tag） | 請求の集計に使うと決めたタグ。有効にすると、タグごとの費用が見られる |
| ☆IAM Identity Center | AWSで、人に一時的な認証情報を渡してログインさせる仕組み |

!!! question "考えてみよう　`CA01-START-002-Q1`"

    予算の知らせは、費用が予算を超えても、リソースを止めません。

    - 知らせが届いてから、あなたが気づいて止めるまでの間にも、費用はかかり続けます。どんなリソースだと、この間の費用が大きくなりますか。
    - 知らせだけに頼らずに、費用の事故を防ぐ方法を、2つ考えてください。

## 手を動かそう

### コンソールで設定する

1. ルートユーザーでサインインし、右上のアカウント名 →「セキュリティ認証情報」で、MFAを割り当てる
2. 同じ画面で、ルートユーザーのアクセスキーがないことを確かめる
3. 「IAM Identity Center」（またはIAM）で、ふだん使う人を作り、以後はその人でサインインする
4. 「Billing and Cost Management」→「予算」→「予算を作成」で、テンプレートの「月次コスト予算」を選ぶ
5. 金額（例：3.5 USD、約500円）と、知らせを受け取るメールアドレスを入れて作成する
6. 「Billing and Cost Management」→「コスト配分タグ」で、`project`が出てきたら有効にする（タグを付けたリソースを作ってから、出てくるまで1日ほどかかる）

```mermaid
flowchart LR
  A1["ルートにMFA<br>キーなし"] --> A2["ふだん用の人<br>Identity Center"] --> A3["予算と知らせ"] --> A4["印の付いたものを探す"] --> C["guardrails.sh で確かめる"]
```

## 自分で書いてみよう　`CA01-START-002-H1`

設定ができているかを、**読むだけ**のコマンドで確かめるスクリプトを書きます。何も作らないので、費用はかかりません。

**作るファイル：** `aws/00-start/02-safe-account/guardrails.sh`

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/00-start/02-safe-account
touch guardrails.sh && chmod +x guardrails.sh
```

<!-- design:aws/00-start/02-safe-account/guardrails.sh -->
**`guardrails.sh`の設計**

1. `aws iam get-account-summary`で、ルートユーザーのMFAとアクセスキーを表示する。
    `--query`で、`AccountMFAEnabled`と`AccountAccessKeysPresent`を取り出す。
2. `aws sts get-caller-identity`で、いま使っている人のARNを表示する（`:root`で終わっていないこと）。
3. `aws budgets describe-budgets`で、予算を表示する。`--account-id`は、`aws sts get-caller-identity`で取り出す。
4. `aws resourcegroupstaggingapi get-resources`で、印（`project=uitho-cloud`）の付いたリソースのARNを表示する。
    - 印で絞るには`--tag-filters`を使う
5. アカウントIDは、ファイルに書かない。`aws sts get-caller-identity`で取り出す。
6. 作る・変えるコマンド（`create`・`update`・`delete`など）は入れない。
<!-- /design -->

書けたら、動作確認をします（ここではファイルの中身だけを確かめます）。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-START-002-H1
```

合格したら、本物のクラウドで実行します。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/00-start/02-safe-account
./guardrails.sh
```

実際に実行した結果です（IDは伏せています）。

```text
== AWS：ルートユーザーのMFAとアクセスキー（MFAは1、キーは0がよい）
{
    "AccountMFAEnabled": 1,
    "AccountAccessKeysPresent": 0
}
== AWS：いま使っているのは、ルートユーザーではないか
arn:aws:iam::111122223333:user/your-name
== AWS：予算
------------------------------------------
|             DescribeBudgets            |
+-------+-----------------------+--------+
| limit |         name          | unit   |
+-------+-----------------------+--------+
|  3.5  |  uitho-cloud-monthly  |  USD   |
+-------+-----------------------+--------+
== AWS：印（project=uitho-cloud）の付いたリソース（片付けたあとは空がよい）
arn:aws:cognito-idp:ap-northeast-1:111122223333:userpool/ap-northeast-1_xxxxxxxx
arn:aws:ecs:ap-northeast-1:111122223333:cluster/uitho-checkin
arn:aws:s3:::uitho-tfstate-xxxxxx
```

最後の3つは、印の付いたリソースです。1つずつ確かめると、次のとおりでした。

| 表示されたもの | 確かめた結果 |
|---|---|
| `uitho-tfstate-…`（S3のバケット） | 03で作る、Terraformの状態ファイルの置き場所。残しておくもの |
| Cognitoのユーザープール | `describe-user-pool`で`ResourceNotFoundException`。もう消えている |
| ECSのクラスター | `describe-clusters`で`INACTIVE`。消したあと、しばらく一覧に残るもの |

印で探した一覧は、「消し忘れの候補」です。候補が出たら、そのサービスのコマンドで、本当に残っているかを確かめます。

!!! question "考えてみよう　`CA01-START-002-Q2`"

    このコースでは、練習用のリソースを、今のアカウントの中でタグ（印）を付けて分けています。

    - アカウント（入れ物）ごと分ける方法と、タグ（印）で分ける方法では、消し忘れや、ほかのリソースを間違えて消す危険に、どんな違いがありますか。
    - 会社でAWSを使うときは、AWS Organizationsでアカウント自体を分けることが多いです。それはなぜだと思いますか。

## Claudeと答え合わせしよう

```text
CA01-START-002-H1
guardrails.sh と実行結果を見て、確かめ漏れがないか見てください。
```

!!! essential "ここが大事"

    - 本物のクラウドを使う前に、予算の知らせを付ける
    - ふつうの予算の知らせは止めない。知らせを見て止めるのは自分
    - ルートユーザーにはMFAを付け、アクセスキーを作らず、ふだんは使わない
    - 作るものすべてに印（`project=uitho-cloud`）を付け、名前の頭に`uitho-`を付ける

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `describe-budgets`で`AccessDeniedException` | 使っている人に、請求の情報を見る権限があるか。ルートユーザーで「IAMユーザーの請求情報へのアクセス」を有効にしたか |
| `get-resources`で、消したはずのリソースが出る | 消した直後は、しばらく一覧に残ることがある。数分後にもう一度実行する |
| 予算のメールが届かない | 迷惑メールのフォルダ。AWSの予算の情報は1日に最大3回の更新で、前の更新から8〜12時間ほどあく |

## 片付け

このレッスンで作った予算と、ふだん使う人は、クラウド編を続ける間は**残しておきます**。クラウド編を終えるときに、16章の最後で消します。

!!! next "次のレベル"

    次のレッスンでは、AWS CLIとTerraformをそろえ、印の付いたものを作って消してみます。
