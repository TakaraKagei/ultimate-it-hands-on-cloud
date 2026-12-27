---
id: CG01-TIER-002
title: コンソールで作る：VPC・ファイアウォールのルール・Cloud SQLへの道
level: クラウド
area: 3層のWebシステム
required: true
time_min: 120
cost: 0円（VPC・サブネット・ファイアウォールのルール・プライベートサービスアクセスは無料）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "VPC networks（Google Cloud）"
    url: "https://cloud.google.com/vpc/docs/vpc"
  - title: "VPC firewall rules"
    url: "https://cloud.google.com/vpc/docs/firewalls"
  - title: "Use IAP for TCP forwarding"
    url: "https://cloud.google.com/iap/docs/using-tcp-forwarding"
  - title: "Health checks overview（probe IP ranges）"
    url: "https://cloud.google.com/load-balancing/docs/health-check-concepts"
  - title: "Configure private services access"
    url: "https://cloud.google.com/vpc/docs/configure-private-services-access"
---

# コンソールで作る：VPC・ファイアウォールのルール・Cloud SQLへの道

## このページでできるようになること

- サブネットを自分で決めるVPCを作り、Google Cloudのサブネットが「リージョンに1つ」で足りる理由を説明できる
- ファイアウォールのルールを、送り元の範囲とタグで絞れる
- Cloud SQLをプライベートIPで使うための道（プライベートサービスアクセス）を作れる
- 作ったネットワークが設計どおりかを、スクリプトで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/02-tier/01-requirements/design.yml` | 01で作った設計 |
| `gcp/02-tier/02-console/netcheck.sh` | 自分で作る（`CG01-TIER-002-H1`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 0円。Cloud NAT（時間の料金がかかる）は、このレッスンでは作らない。03でTerraformから作る |
| かかる時間 | コンソールの操作に約30分。消すのに約2分（実際に消したときの時間） |
| 必要な権限 | 練習用プロジェクトの編集者。Compute EngineとService NetworkingのAPIを有効にする |
| 作るもの | VPC 1つ、サブネット1つ、ファイアウォールのルール2つ、IPアドレスの範囲1つ、ピアリング1つ |
| 気をつけること | 名前は、下の表のとおりにする（チェックのスクリプトが名前で探す） |

!!! tip "コンソールで迷ったら"

    00章で入れたClaude in Chromeに、画面を見てもらいながら進められます。ログインやパスワードの入力は、自分で行ってください。

!!! mydiagram "今回作るアーキテクチャ"

    02章の最初のレッスンで描いた自分の構成図（`gcp/02-tier/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の中の**ネットワーク**（VPC・サブネット・ファイアウォールのルール・Cloud SQL への道）です
    - どの矢印を、どのファイアウォールのルールで許すかを、図に書きこもう

## 案件の場面

!!! case "設計のレビューのあとで"

    **先輩 真壁さん：** 設計はOK。いきなりTerraformで書く前に、一度コンソールでネットワークを手で作ってみよう。Google CloudのVPCは、AWSに慣れた人ほど戸惑うところがある。サブネットの数も、ルールの付け方も違うから、手で作って確かめよう。
    **あなた：** はい。作ったあとで、設計どおりかをスクリプトで確かめます。

## まずイメージをつかもう

!!! analogy "例えると"

    Google CloudのVPCは、**全国にまたがる1つの敷地**です。

    - サブネットは、地域（リージョン）ごとの区画。東京の区画は、東京の3つのゾーン（建物）すべてにまたがる
    - ファイアウォールのルールは、敷地全体の「入口の決まり」。「この名札（タグ）を付けた人には、この窓口（範囲）からだけ入ってよい」と書く
    - 何も書かなければ、外から入ることはできない（受け入れは、初めから全部だめ）
    - データベース（Cloud SQL）は、Googleが管理する隣の敷地にある。専用の通路（ピアリング）でつなぐ

    **例えが合わないところ：** 本物の名札は、本人しか付けられません。VMのタグは、VMを編集できる人ならだれでも付けられます。厳しく分けたいときは、タグの代わりにサービスアカウントで書きます。

```mermaid
flowchart LR
  LB["ロードバランサー<br>ヘルスチェック<br>35.191.0.0/16・130.211.0.0/22"] -->|"8080<br>タグ shop-app"| A
  IAP["IAP<br>35.235.240.0/20"] -->|"22<br>タグ shop-app"| A
  subgraph VPC["VPC uitho-maruyama"]
    A["サブネット app 10.30.0.0/24<br>東京（3つのゾーンにまたがる）"]
  end
  A -->|"ピアリング<br>10.x.x.x/20 の範囲"| SQL[("Cloud SQL<br>Googleの側のVPC")]
```

## 仕組みを知ろう

### 1. サブネットは、リージョンに1つで足りる

Google Cloudのサブネットは、リージョンの中のすべてのゾーンにまたがります。AWSのように、ゾーンごとにサブネットを分ける必要はありません。2つのゾーンにVMを分けて置いても、同じサブネット`10.30.0.0/24`の中のアドレスを使います。

サブネットを作るときは、「限定公開の Google アクセス」をオンにします。外部IPアドレスのないVMでも、Secret ManagerなどのGoogleのAPIを使えるようになります。

### 2. ファイアウォールのルールは、VPCに付けて、タグで絞る

ルールは、サブネットではなくVPCに付けます。何も書かなければ、受け入れは全部だめ（暗黙の拒否）、外への送信は全部よい（暗黙の許可）です。自分で作ったVPCには、初めから入っている許可のルールはありません。プロジェクトに最初からある`default`ネットワークには、`default-allow-ssh`（どこからでも22番）などが入っているので、使いません。

| ルール | 送り元 | 対象 | 許すもの | 理由 |
|---|---|---|---|---|
| `uitho-maruyama-lb-to-app` | `35.191.0.0/16`・`130.211.0.0/22` | タグ`shop-app` | TCP 8080 | ロードバランサーのヘルスチェックと、プロキシからの通信 |
| `uitho-maruyama-iap-ssh` | `35.235.240.0/20` | タグ`shop-app` | TCP 22 | IAP（Identity-Aware Proxy）を通したSSHだけ。インターネットから22番は開けない |

送り元の範囲は、どちらもGoogle Cloudのドキュメントに書かれている範囲です。

### 3. Cloud SQLへの道

Cloud SQLのプライベートIPは、Googleが管理する別のVPCにあります。自分のVPCの中から、IPアドレスの範囲を1つ貸し出し（`/20`）、`servicenetworking`とピアリングでつなぎます。これを**プライベートサービスアクセス**と呼びます。AWSのように、データベース用のサブネットを自分で作るのではありません。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ファイアウォールのルール（Firewall rule） | VPCに付ける、通してよい通信の決まり。送り元・対象（タグなど）・ポートで書く |
| <span class="term-star">★</span>プライベートサービスアクセス | Cloud SQLなどGoogleが管理するサービスに、自分のVPCからプライベートIPでつなぐ仕組み |
| ☆ネットワークタグ（Network tag） | VMに付ける名札。ファイアウォールのルールの対象を絞るのに使う |
| ☆限定公開の Google アクセス | 外部IPアドレスのないVMから、GoogleのAPIを使えるようにするサブネットの設定 |

!!! question "考えてみよう　`CG01-TIER-002-Q1`"

    新人のAさんが、VMにSSHでつながらなかったので、「とりあえず」送り元`0.0.0.0/0`・TCP 22・対象「ネットワーク上のすべてのインスタンス」のルールを足しました。

    - 今のVMには外部IPアドレスがありません。このルールで、すぐに困ることは起きますか。
    - のちのち、どんなときに危なくなりますか。つながらなかった本当の原因は、何だと思いますか。

## コンソールで作ろう

コンソールの上で、練習用のプロジェクトが選ばれていることを確かめてから始めます。

### 1. VPCとサブネット

1. 「VPC ネットワーク」で「VPC ネットワークを作成」を選ぶ。名前は`uitho-maruyama`
2. 「サブネット作成モード」は「カスタム」
3. 新しいサブネット：名前`uitho-maruyama-app`、リージョン`asia-northeast1`、IPv4の範囲`10.30.0.0/24`、「限定公開の Google アクセス」はオン
4. 「ファイアウォール ルール」の候補が出ても、どれにもチェックを入れずに作成する

### 2. ファイアウォールのルール（2つ）

1. 「VPC ネットワーク」→「ファイアウォール」で「ファイアウォール ルールを作成」を選ぶ
2. 上の表のとおりに、名前・ネットワーク（`uitho-maruyama`）・方向（上り）・ターゲット（「指定されたターゲット タグ」に`shop-app`）・送り元のIPv4の範囲・プロトコルとポートを入れる

### 3. Cloud SQLへの道

1. 「VPC ネットワーク」で`uitho-maruyama`を開き、「プライベート サービス接続」のタブを選ぶ
2. 「IP 範囲の割り振り」で、名前`uitho-maruyama-sql-range`、「自動で割り振る」、接頭辞の長さ`20`
3. 「サービスへのプライベート接続」で、手順2の範囲を選んで接続を作る

画面で迷ったときのために、同じものを作る`gcloud`のコマンドを載せます。どれも、本物で作ったときのコマンドです。

```bash
N=uitho-maruyama
gcloud compute networks create $N --subnet-mode=custom
gcloud compute networks subnets create $N-app --network=$N --region=asia-northeast1 \
  --range=10.30.0.0/24 --enable-private-ip-google-access
gcloud compute firewall-rules create $N-lb-to-app --network=$N --direction=INGRESS \
  --source-ranges=35.191.0.0/16,130.211.0.0/22 --target-tags=shop-app --allow=tcp:8080
gcloud compute firewall-rules create $N-iap-ssh --network=$N --direction=INGRESS \
  --source-ranges=35.235.240.0/20 --target-tags=shop-app --allow=tcp:22
gcloud compute addresses create $N-sql-range --global --purpose=VPC_PEERING --prefix-length=20 --network=$N
gcloud services vpc-peerings connect --service=servicenetworking.googleapis.com --ranges=$N-sql-range --network=$N
```

## 自分で書いてみよう　`CG01-TIER-002-H1`

**作るファイル：** `gcp/02-tier/02-console/netcheck.sh`

```bash
mkdir -p ~/ultimate-it-hands-on-cloud/1-workspace/gcp/02-tier/02-console
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/02-tier/02-console
touch netcheck.sh
```

<!-- design:gcp/02-tier/02-console/netcheck.sh -->
**`netcheck.sh`の設計**

1. 環境変数`NETWORK`でネットワークを受け取る。`networks describe`の`x_gcloud_subnet_mode`が`CUSTOM`か。
2. `NETWORK-app`のサブネットで、`privateIpGoogleAccess`がオンか。
3. `firewall-rules list`を、`value(…)`の形（タブ区切り）で1回だけ取り、スクリプトの中で絞る。
    - 一覧を取れなかったら、`NG`にして止める
    - このネットワークの、受け入れで、無効にしていないルールだけを見る。見たルールの数を数え、0なら`NG`
4. それぞれのルールで調べる。
    - 送り元に`0.0.0.0/0`がないか
    - 22番を許すなら、送り元がIAPの範囲だけか
    - 8080番を許すなら、送り元がヘルスチェックの2つの範囲だけで、タグが付いているか
5. `purpose=VPC_PEERING`の範囲と、`vpc-peerings list`のピアリングがあるか。
6. `OK`・`NG`を1行ずつ表示し、最後に`exit $fail`。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-TIER-002-H1
cd gcp/02-tier/02-console
NETWORK=uitho-maruyama bash netcheck.sh
```

### 確かめる

上のコマンドでネットワークを作り、模範解答のスクリプトで確かめた結果です。

```text
OK   サブネットを自分で決めるモード（custom）
OK   アプリのサブネットで、限定公開の Google アクセスがオン
OK   受け入れの規則を 2 個調べた
OK   インターネット全体（0.0.0.0/0）から受け入れる規則がない
OK   22番（SSH）は IAP の範囲からだけ
OK   8080番は、ヘルスチェックの範囲から、タグの付いた VM にだけ
OK   プライベートサービスアクセス用の範囲がある（uitho-maruyama-sql-range）
OK   servicenetworking とのピアリングがある
```

わざと壊して、見つけられるかも試しました。どこからでも22番を許すルールと、`10.0.0.0/8`から8080番を許すルール（タグなし）を足しました。

```text
NG   0.0.0.0/0 から受け入れる規則がある： uitho-maruyama-bad-ssh
NG   22番を IAP 以外からも受け入れる規則がある： uitho-maruyama-bad-ssh
NG   8080番の規則が広すぎる： uitho-maruyama-bad-app
```

!!! warning "最初のスクリプトは、壊れていても OK と言った"

    模範解答を書く途中で、2回まちがえました。どちらも、ルールを1つも調べないまま`OK`を出していました。

    - `--filter`の書き方がまちがっていて、一覧の取得がエラーになった。エラーでも先へ進み、「悪いルールは見つからない」と`OK`を出した
    - 一覧の形を`csv`にしたら、区切りが思った文字にならず、どのルールも読み飛ばした
    「調べられなかった」と「問題がなかった」を分けるために、取得に失敗したら止め、調べたルールの数を表示します。

!!! question "考えてみよう　`CG01-TIER-002-Q2`"

    8080番のルールの対象を、タグ`shop-app`ではなく「ネットワーク上のすべてのインスタンス」にしたとします。

    - 今は同じように動きます。のちのち、どんな困りごとが起きる可能性がありますか（同じVPCに、管理用のVMを置いた場合を考えてください）。
    - タグの代わりに、サービスアカウントを対象にすると、何がよくなりますか。

## Claudeと答え合わせしよう

```text
CG01-TIER-002-H1
netcheck.sh を見て、見落としている確認や、誤って OK になる場合がないか指摘してください。
```

!!! essential "ここが大事"

    - サブネットはリージョンに1つ。ゾーンをまたいでも、同じサブネットを使う
    - 受け入れは初めから全部だめ。必要な送り元と対象（タグ）だけを、ルールで開ける
    - Cloud SQLへは、範囲を貸し出してピアリングでつなぐ（プライベートサービスアクセス）
    - 確かめるスクリプトは、「調べられなかった」を`OK`にしない。わざと壊して、見つけられるかも試す

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| サブネットが自動で全部のリージョンにできた | 作成モードが「自動」になっていないか。「カスタム」で作り直す |
| ピアリングの接続でエラー | Service NetworkingのAPIを有効にしたか。範囲を先に作ったか |
| `netcheck.sh`がサブネットを見つけない | 名前が`NETWORK`の値＋`-app`になっているか |
| 22番でつながらない | 送り元が`35.235.240.0/20`で、VMにタグ`shop-app`が付いているか。`gcloud compute ssh --tunnel-through-iap`を使ったか |

## 片付け

03では、Terraformで同じ名前のネットワークを作ります。名前がぶつからないように、ここで作ったものを消しておきます。

```bash
N=uitho-maruyama
gcloud services vpc-peerings delete --network=$N --service=servicenetworking.googleapis.com --quiet
gcloud compute addresses delete $N-sql-range --global --quiet
gcloud compute firewall-rules delete $N-lb-to-app $N-iap-ssh --quiet
gcloud compute networks subnets delete $N-app --region=asia-northeast1 --quiet
gcloud compute networks delete $N --quiet
gcloud compute networks list
```

実際に消したときは、最初のピアリングの削除がエラーで止まりました。続けて、範囲・ルール・サブネット・ネットワークの順に消すと、ネットワークまで消せました。最後のコマンドで、`uitho-maruyama`が残っていないことを確かめます。

!!! next "次のレッスン"

    次のレッスンでは、このネットワークに、Cloud NAT・マネージドインスタンスグループ・Cloud SQL・ロードバランサーを足した全体を、Terraformで作ります。
