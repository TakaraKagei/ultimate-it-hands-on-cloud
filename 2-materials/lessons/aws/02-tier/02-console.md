---
id: CA01-TIER-002
title: コンソールで作る：3層のネットワーク
level: クラウド
area: 3層のWebシステム
required: true
time_min: 120
cost: ほぼ0円（VPC・サブネット・ルートテーブル・セキュリティグループ・ゲートウェイ型のエンドポイントは無料）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Create a VPC（Amazon VPC User Guide）"
    url: "https://docs.aws.amazon.com/vpc/latest/userguide/create-vpc.html"
  - title: "Configure route tables（Amazon VPC）"
    url: "https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html"
  - title: "Security group rules（Amazon VPC）"
    url: "https://docs.aws.amazon.com/vpc/latest/userguide/security-group-rules.html"
  - title: "Gateway endpoints for Amazon S3"
    url: "https://docs.aws.amazon.com/vpc/latest/privatelink/vpc-endpoints-s3.html"
---

# コンソールで作る：3層のネットワーク

## このページでできるようになること

- VPCを「公開・アプリ・データベース」の3つの層に分け、2つのゾーンに置ける
- ルートテーブルで、層ごとに「どこへ出られるか」を決められる
- セキュリティグループを、IPアドレスの範囲ではなく「グループからの許可」でつなげられる
- 作ったネットワークが設計どおりかを、スクリプトで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/02-tier/01-requirements/design.yml` | 01で作った設計 |
| `aws/02-tier/02-console/netcheck.sh` | 自分で作る（`CA01-TIER-002-H1`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | ほぼ0円。このレッスンでは、NATゲートウェイ（時間の料金がかかる）は作らない。03でTerraformから作る |
| かかる時間 | コンソールの操作に約40分 |
| 必要な権限 | VPCを作れること（00章の練習用の権限） |
| 作るもの | VPC 1つ、サブネット6つ、インターネットゲートウェイ1つ、ルートテーブル3つ、セキュリティグループ3つ、S3へのゲートウェイ型のエンドポイント1つ |
| 気をつけること | 名前は、下の表のとおりにする（チェックのスクリプトが名前で探す）。すべてに`project = uitho-cloud`のタグを付ける |

!!! tip "コンソールで迷ったら"

    00章で入れたClaude in Chromeに、画面を見てもらいながら進められます。ログインやパスワードの入力は、自分で行ってください。

!!! mydiagram "今回作るアーキテクチャ"

    02章の最初のレッスンで描いた自分の構成図（`aws/02-tier/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中の**ネットワーク**（VPC・3種類のサブネット・ルート・セキュリティグループ）です
    - 図にサブネットの区切りがなければ、描き足そう。どの矢印を、どのセキュリティグループで許すかも書きこもう

## 案件の場面

!!! case "設計のレビューのあとで"

    **先輩 真壁さん：** 設計はOK。いきなりTerraformで書く前に、一度コンソールでネットワークを手で作ってみよう。サブネットとルートテーブルの関係が、手で作ると体に入るから。
    **あなた：** はい。作ったあとで、設計どおりかをスクリプトで確かめます。

## まずイメージをつかもう

!!! analogy "例えると"

    VPCは「敷地」、サブネットは「敷地の中の建物」、ルートテーブルは「建物ごとの、出口の案内板」です。

    - 公開の建物（公開サブネット）：案内板に「外の道路へ（インターネットゲートウェイ）」がある
    - アプリの建物：「外へ出るときは、受付（NAT）を通る」。外から直接は入れない
    - 倉庫（データベースのサブネット）：外への案内板がない。敷地の中だけ

    セキュリティグループは、建物の入口の「名簿」です。「アプリの社員証を持つ人だけ倉庫に入れる」のように、IPアドレスではなく**グループ**で書けます。

    **例えが合わないところ：** 本物の建物は動きませんが、サーバーは増えたり入れ替わったりして、IPアドレスが変わります。だから名簿をIPアドレスで書かず、グループで書きます。

```mermaid
flowchart TB
  IGW["インターネット<br>ゲートウェイ"]
  subgraph VPC["VPC 10.20.0.0/16"]
    P["公開 10.20.0.0/24・10.20.1.0/24<br>ルート：0.0.0.0/0 → IGW"]
    A["アプリ 10.20.10.0/24・10.20.11.0/24<br>ルート：S3 → エンドポイント（03でNATを足す）"]
    D["データベース 10.20.20.0/24・10.20.21.0/24<br>ルート：VPCの中だけ"]
  end
  IGW <--> P
  P -->|"8080（ALBのSG → アプリのSG）"| A
  A -->|"5432（アプリのSG → DBのSG）"| D
```

## 仕組みを知ろう

### 1. アドレスの割り当て

VPCを`10.20.0.0/16`にし、`/24`のサブネットを層ごとに番号の帯で分けます。番号の帯をそろえると、アドレスを見ただけで層が分かります。

| 名前 | ゾーン | アドレス | 層 |
|---|---|---|---|
| `uitho-maruyama-public-a` | ap-northeast-1a | 10.20.0.0/24 | 公開（ロードバランサー） |
| `uitho-maruyama-public-c` | ap-northeast-1c | 10.20.1.0/24 | 公開 |
| `uitho-maruyama-app-a` | ap-northeast-1a | 10.20.10.0/24 | アプリ |
| `uitho-maruyama-app-c` | ap-northeast-1c | 10.20.11.0/24 | アプリ |
| `uitho-maruyama-db-a` | ap-northeast-1a | 10.20.20.0/24 | データベース |
| `uitho-maruyama-db-c` | ap-northeast-1c | 10.20.21.0/24 | データベース |

`/24`は256個のアドレスですが、AWSは各サブネットで5つを予約するので、使えるのは251個です（中級のネットワークの章の復習）。

### 2. ルートテーブルとメインのルートテーブル

サブネットは、必ずどれか1つのルートテーブルに従います。明示的に関連付けなかったサブネットは、VPCの**メインのルートテーブル**に従います。メインのルートテーブルにインターネットへの道を足すと、関連付けを忘れたサブネットがすべて公開になってしまいます。メインには何も足さず、層ごとにルートテーブルを作って関連付けます。

### 3. セキュリティグループをグループでつなぐ

| グループ | 入ってよいもの | 理由 |
|---|---|---|
| `uitho-maruyama-alb` | どこからでも、TCP 80 | 利用者のブラウザ |
| `uitho-maruyama-app` | `uitho-maruyama-alb`から、TCP 8080 | ロードバランサーからだけ。22番は開けない |
| `uitho-maruyama-db` | `uitho-maruyama-app`から、TCP 5432 | アプリからだけ |

セキュリティグループは「状態を覚える（ステートフル）」ので、入ってきた通信への返事は、出ていく規則がなくても返せます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ルートテーブル（Route table） | サブネットから出ていく通信の、行き先ごとの道を決める表 |
| <span class="term-star">★</span>セキュリティグループ（Security group） | サーバーなどの入口・出口で、通してよい通信を決める仕組み。ステートフル |
| ☆ゲートウェイ型のエンドポイント | S3・DynamoDBへ、インターネットを通らずにつなぐ道。無料 |

!!! question "考えてみよう　`CA01-TIER-002-Q1`"

    新人のAさんが、データベースのサブネットを作ったあと、ルートテーブルへの関連付けを忘れました。

    - このサブネットは、どのルートテーブルに従いますか。
    - Aさんが、以前に「とりあえず動かすため」にメインのルートテーブルへ`0.0.0.0/0 → インターネットゲートウェイ`を足していたら、何が起きますか。

## コンソールで作ろう

AWSのマネジメントコンソールで、リージョンが**東京**（ap-northeast-1）になっていることを確かめてから始めます。

### 1. VPC

1. VPCのコンソールで、**Your VPCs** → **Create VPC**。
2. **Resources to create**で**VPC only**を選ぶ。
3. **Name tag**に`uitho-maruyama`、**IPv4 CIDR**に`10.20.0.0/16`。
4. **Tags**に`project` = `uitho-cloud`を足して、**Create VPC**。
5. 作ったVPCを選び、**Actions** → **Edit VPC settings**で、**Enable DNS hostnames**にチェックを入れる（03でRDSの名前を使うため）。

### 2. サブネット（6つ）

1. **Subnets** → **Create subnet**。**VPC ID**で`uitho-maruyama`を選ぶ。
2. 上の表のとおりに、**Subnet name**・**Availability Zone**・**IPv4 subnet CIDR block**を入れる。**Add new subnet**で、1回に6つまとめて作れる。
3. それぞれに`project` = `uitho-cloud`のタグを付ける。

### 3. インターネットゲートウェイ

1. **Internet gateways** → **Create internet gateway**。名前は`uitho-maruyama`。
2. 作ったら、**Actions** → **Attach to VPC**で`uitho-maruyama`に付ける。

### 4. ルートテーブル（3つ）

1. **Route tables** → **Create route table**を3回。名前は`uitho-maruyama-public`・`uitho-maruyama-app`・`uitho-maruyama-db`。
2. `uitho-maruyama-public`：**Routes** → **Edit routes** → **Add route**を押す。**Destination**は`0.0.0.0/0`、**Target**は**Internet Gateway**。
3. それぞれの**Subnet associations** → **Edit subnet associations**で、同じ層の2つのサブネットを関連付ける。
4. `uitho-maruyama-app`と`uitho-maruyama-db`には、まだ道を足さない。

### 5. S3へのゲートウェイ型のエンドポイント

1. **Endpoints** → **Create endpoint**。名前は`uitho-maruyama-s3`。
2. **Type**で**AWS services**、サービスは`com.amazonaws.ap-northeast-1.s3`の**Gateway**を選ぶ。
3. **VPC**は`uitho-maruyama`、**Route tables**は`uitho-maruyama-app`だけを選ぶ。

### 6. セキュリティグループ（3つ）

1. **Security groups** → **Create security group**。**VPC**は`uitho-maruyama`。
2. 上の表の順に作る。**Inbound rules**の**Source**で**Custom**を選び、`sg-`で始まるグループを選ぶ。
3. 先に`alb`、次に`app`、最後に`db`の順に作ると、参照するグループを選べる。

## 自分で書いてみよう　`CA01-TIER-002-H1`

**作るファイル：** `aws/02-tier/02-console/netcheck.sh`

<!-- design:aws/02-tier/02-console/netcheck.sh -->
**`netcheck.sh`の設計**

1. 環境変数`VPC_NAME`で、`describe-vpcs`の`Name=tag:Name`から VPC を探す。見つからなければ終わる。
2. `public`・`app`・`db`のそれぞれで、名前に`-層-`を含むサブネットが、2つ以上のゾーンにあるかを数える。
3. 関数`target_of サブネットID`：
    - `association.subnet-id`で、サブネットに関連付けられたルートテーブルを探す
    - なければ、`association.main=true`（メイン）のルートテーブル
    - そのルートテーブルの`0.0.0.0/0`の行き先（`GatewayId`・`NatGatewayId`）を返す
4. 公開は`igw-`へ出る、アプリは`igw-`に直接つながらない、データベースは外への道がない、を確かめる。
5. アプリとデータベースのサブネットで、`MapPublicIpOnLaunch`が`true`のものがないか。
6. `describe-security-group-rules`で調べる。
    - データベースのグループに、IPの範囲（`CidrIpv4`）での許可がないか
    - アプリのグループで、22番が開いていないか
7. `OK`・`NG`を1行ずつ表示し、最後に`exit $fail`（NGが1つでもあれば1）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-TIER-002-H1
cd aws/02-tier/02-console
VPC_NAME=uitho-maruyama bash netcheck.sh
```

### 確かめる

同じネットワークをCLIで作り、模範解答のスクリプトで確かめた結果です（IDは伏せています）。

```text
OK   public のサブネットが 2 つのゾーンにある
OK   app のサブネットが 2 つのゾーンにある
OK   db のサブネットが 2 つのゾーンにある
OK   公開サブネット subnet-xxxx は、インターネットゲートウェイへ出る
OK   公開サブネット subnet-xxxx は、インターネットゲートウェイへ出る
OK   アプリのサブネット subnet-xxxx は、インターネットから直接入れない
OK   アプリのサブネット subnet-xxxx は、インターネットから直接入れない
OK   データベースのサブネット subnet-xxxx に、外への道がない
OK   データベースのサブネット subnet-xxxx に、外への道がない
OK   アプリとデータベースのサブネットは、パブリック IP を自動で付けない
OK   データベースのセキュリティグループは、IP の範囲ではなくグループで許可している
OK   アプリのセキュリティグループで、22番（SSH）を開けていない
```

わざと壊して、見つけられるかも試しました。データベースのルートテーブルに`0.0.0.0/0 → インターネットゲートウェイ`を足し、アプリのグループに22番を開けました。

```text
NG   データベースのサブネット subnet-xxxx に、外への道がある（igw-xxxx None）
NG   データベースのサブネット subnet-xxxx に、外への道がある（igw-xxxx None）
NG   アプリで22番が開いている
```

!!! question "考えてみよう　`CA01-TIER-002-Q2`"

    `uitho-maruyama-db`のセキュリティグループの入口を、「アプリのグループから」ではなく「`10.20.10.0/23`から、TCP 5432」と書いたとします。

    - 今は同じように動きます。のちのち、どんな困りごとが起きる可能性がありますか（アプリのサブネットに、別の役割のサーバーを置いた場合を考えてください）。
    - 出口（アウトバウンド）の規則を、すべて許可のままにしておくことの危うさも考えてください。

## Claudeと答え合わせしよう

```text
CA01-TIER-002-H1
netcheck.sh を見て、見落としている確認や、誤って OK になる場合がないか指摘してください。
```

!!! essential "ここが大事"

    - 層ごとにルートテーブルを作り、メインのルートテーブルには道を足さない
    - セキュリティグループは、IPの範囲ではなくグループで許可する
    - 手で作ったものは、スクリプトで確かめる。わざと壊して、見つけられるかも試す

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| ルートの**Target**にインターネットゲートウェイが出てこない | ゲートウェイをVPCに**Attach**したか |
| セキュリティグループの**Source**に、ほかのグループが出てこない | 同じVPCのグループか。参照するグループを先に作ったか |
| `netcheck.sh`がサブネットを見つけない | 名前が`uitho-maruyama-public-a`のように、`-層-`を含んでいるか |

## 片付け

03では、Terraformで同じ名前のネットワークを作ります。名前がぶつからないように、ここで作ったものを消しておきます。

1. VPCのコンソールの**Endpoints**で、`uitho-maruyama-s3`を削除する。
2. **Your VPCs**で`uitho-maruyama`を選び、**Actions** → **Delete VPC**。サブネット・ルートテーブル・インターネットゲートウェイ・セキュリティグループも、一緒に消すかを聞かれる。中身を確かめてから消す。
3. 00章の`leftovers.sh`で、`uitho-maruyama`のものが残っていないかを確かめる。

!!! next "次のレベル"

    次のレッスンでは、このネットワークに、NAT・ロードバランサー・Auto Scaling・RDSを足した全体を、Terraformで作ります。
