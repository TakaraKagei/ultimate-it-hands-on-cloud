---
id: CA01-NET-001
title: ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前
level: クラウド
area: ネットワーク
required: true
time_min: 120
cost: 無料（手元で設計とプログラムを書く）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "VPC CIDR blocks"
    url: "https://docs.aws.amazon.com/vpc/latest/userguide/vpc-cidr-blocks.html"
  - title: "Subnet CIDR blocks（予約されるアドレス）"
    url: "https://docs.aws.amazon.com/vpc/latest/userguide/subnet-sizing.html"
  - title: "AWS Direct Connect pricing"
    url: "https://aws.amazon.com/directconnect/pricing/"
  - title: "AWS Site-to-Site VPN pricing"
    url: "https://aws.amazon.com/vpn/pricing/"
  - title: "AWS Transit Gateway pricing"
    url: "https://aws.amazon.com/transit-gateway/pricing/"
  - title: "Amazon VPC pricing（NAT ゲートウェイ・ゲートウェイ型エンドポイント）"
    url: "https://aws.amazon.com/vpc/pricing/"
  - title: "RFC 1918: Address Allocation for Private Internets"
    url: "https://www.rfc-editor.org/rfc/rfc1918"
---

# ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前

## このページでできるようになること

- 社内とクラウドで重ならない、将来の分も考えたアドレスの計画を作れる
- 工場とクラウドのつなぎ方を、インターネットを通るか・費用・準備の期間で比べられる
- インターネットを通らないでAWSのサービスを使う仕組みと、社内だけの名前を設計できる
- アドレスの計画の誤りを、プログラムで見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/13-net/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `aws/13-net/data/current.yml` | 最初からある（長谷川さんが書いた、いまの計画） |
| `aws/13-net/01-requirements/network.yml` | 自分で作る（`CA01-NET-001-H1`） |
| `aws/13-net/01-requirements/cidr_plan.py` | 自分で作る（`CA01-NET-001-H2`） |

## 案件の場面

!!! case "工場のデータは、インターネットに出したくない"

    **情報システム課 長谷川さん：** 工場の機械のデータをクラウドに集めたいんです。でも、取引先との約束で、インターネットは通せません。
    **設備担当 小野寺さん：** 工場の機械は200台あります。アドレスを変えるのは、できれば避けたいです。
    **先輩 真壁さん：** まず、アドレスの地図を作ろう。重なっていると、あとから直すのがいちばん大変なんだ。

`hearing.md`を読んでから進みます。

## まずイメージをつかもう

!!! analogy "例えると"

    アドレスの計画は、**住所の番地の割り当て**に似ています。

    - 本社・工場・クラウドは、それぞれ別の町。町の中では、番地が重ならないように家を建てる
    - 町どうしを道でつなぐと、同じ番地の家が2つの町にあると、郵便が迷子になる
    - 将来できる町の分も、番地を先に取っておく

    **例えが合わないところ：** 本物の住所は一度決めると変わりませんが、ネットワークのアドレスは変えられます。ただし、200台の機械の設定を変えるのは大変なので、最初に決めておくのがいちばん安上がりです。

```mermaid
flowchart LR
  subgraph ON["社内（閉域網）"]
    HQ["本社<br>192.168.1.0/24"]
    FA["工場<br>192.168.10.0/24"]
  end
  subgraph AWS["AWS（10.16.0.0/12 の中だけ）"]
    PROD["本番 VPC<br>10.16.0.0/16"]
    DEV["開発 VPC<br>10.17.0.0/16"]
    S3["S3"]
  end
  FA -- "Direct Connect<br>（インターネットを通らない）" --> PROD
  HQ --- FA
  PROD -- "ゲートウェイ型<br>エンドポイント" --> S3
  DEV -. "つながない" .- PROD
```

## 仕組みを知ろう

### 1. アドレスの計画

社内やクラウドの中では、RFC 1918で決められた「プライベートなアドレス」を使います。`10.0.0.0/8`・`172.16.0.0/12`・`192.168.0.0/16`の3つです。

| 決めること | このシステムでは | 理由 |
|---|---|---|
| クラウド全体の範囲 | `10.16.0.0/12` | 社内の`192.168`とも、試しに作ったVPC（`172.31.0.0/16`）とも重ならない |
| VPC 1つの大きさ | `/16`（約6万5千） | AWSのVPCは`/16`から`/28`まで。あとから広げるより、最初に余裕を持たせる |
| サブネット | 本番のアプリは`/22`を2つ | 2つのアベイラビリティゾーンに置く。1つのゾーンが止まっても動く |
| 将来の分 | ステージング・共有・九州用 | まだ作らないが、ほかに使わないと決めておく |

AWSは、サブネットごとに5つのアドレスを使います。`/24`（256個）なら、使えるのは251個です。300台を置きたいサブネットに`/24`では足りません。

### 2. 重なりを、使っている範囲で見る

長谷川さんのメモでは、本社も工場も`192.168.0.0/16`です。そのままでは重なります。ただ、実際に使っているのは本社が`192.168.1.0/24`、工場が`192.168.10.0/24`で、重なっていません。

ルートを`/16`で書くと、どちらに送るか決められません。使っている`/24`で書けば、アドレスを付け直さずにつなげます。九州の工場には、先に`192.168.20.0/24`を割り当ててもらいます。

### 3. 工場からクラウドへのつなぎ方

| つなぎ方 | インターネット | 月の費用（東京） | 準備 | 合うとき |
|---|---|---|---|---|
| Site-to-Site VPN | 通る（暗号化） | 約5,300円（1時間$0.048） | 1日 | 早くつなぎたい。インターネットを通してもよい |
| Direct Connect（ホスト型50Mbps） | 通らない | 約3,200円（1時間$0.029）と通信会社の料金 | 2〜4週間 | 閉域網がすでにある。インターネットを通せない |
| HTTPSでインターネットから | 通る | 0円 | すぐ | 工場からインターネットに出られる |

やまびこ製作所は、すでに通信会社の閉域網を使っています。その閉域網からAWSにつなぐDirect Connectが、約束にも合い、費用も小さくなります。機械のデータは、200台が1秒に1件ずつ送っても1Mbpsに届かないので、50Mbpsで足ります。

### 4. VPCどうしをつなぐか

VPCが増えると、全部をつなぎたくなります。でも、開発から本番へ道があると、開発の誤りが本番に届きます。今回は本番だけを工場とつなぎ、開発はつなぎません。

VPCや拠点が増えたら、Transit Gateway（ハブ）にまとめます。東京では、つなぐ先1つごとに1時間$0.07です。3つつなぐと月に約23,000円なので、今の予算では使いません。

### 5. インターネットに出ずに、AWSのサービスを使う

| 仕組み | 使えるサービス | 費用（東京） |
|---|---|---|
| ゲートウェイ型エンドポイント | S3・DynamoDB | 無料 |
| インターフェース型エンドポイント（PrivateLink） | SSM・STSなど多くのサービス | 1つ・1ゾーンで1時間$0.014 |
| NATゲートウェイ | インターネット全体への出口 | 1時間$0.062（月約6,800円）と、1GBごとに$0.062 |

出口（NATゲートウェイ）を作らなければ、サーバーからインターネットへは出られません。要るサービスにだけ、エンドポイントで道を作ります。

### 6. 社内だけの名前

`api.factory.yamabiko.internal`のような名前は、Route 53のプライベートホストゾーンで作ります。VPCの中からだけ引けます。月に1ゾーン$0.50です。

社内のDNSから引くには、Route 53 Resolverの受信用エンドポイントを使う方法があります。ただし、1つの口で1時間$0.125かかり、2つで月約27,000円です。名前が少ないうちは、社内のDNSに手で登録します。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>CIDR | `10.16.0.0/16`のように、アドレスの範囲を「始まり/固定する桁の数」で書く書き方 |
| <span class="term-star">★</span>プライベートなアドレス | 社内やクラウドの中だけで使うアドレス（RFC 1918） |
| ☆Direct Connect | 専用の回線で、インターネットを通らずにAWSへつなぐ仕組み |
| ☆VPCエンドポイント | インターネットに出ずに、VPCからAWSのサービスを使う入口 |
| ☆プライベートホストゾーン | VPCの中だけで引ける名前を置く、Route 53の場所 |

## 自分で書いてみよう　`CA01-NET-001-H1`

**作るファイル：** `aws/13-net/01-requirements/network.yml`

<!-- design:aws/13-net/01-requirements/network.yml -->
**`network.yml`の設計**

1. `sites`：本社と工場の、実際に使っている範囲。`onprem_overlap_note`に、重なりをどう扱うか。
2. `cloud`：
    - `supernet`（クラウド全体の範囲）と`reserved_per_subnet: 5`
    - `vpcs`：`name`・`cidr`・`subnets`（`name`・`cidr`・`az`・`hosts`）。本番は2つのゾーン
    - `reserved_for_future`：将来の環境と拠点の分（2つ以上）
3. `connectivity`：
    - `factory_to_cloud`：`options`（3つ以上。`name`・`internet`・`monthly_yen`・`lead_time`・`note`）、`choice`・`reason`・`backup`
    - `between_vpcs`（今と将来）、`dev_to_prod: false`
4. `private_service_access`：ゲートウェイ型・インターフェース型のエンドポイント、`nat_gateway`。
5. `dns`：`private_zone`・`records`・社内からの引き方。
6. `cost_yen_per_month`：項目ごとの金額。合計が`budget_yen_per_month`に入ること。
7. `not_doing`：今回しないことと理由（2つ以上）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-NET-001-H1
```

## 計画の誤りを見つけよう　`CA01-NET-001-H2`

**作るファイル：** `aws/13-net/01-requirements/cidr_plan.py`

Pythonの`ipaddress`を使います。`ip_network("10.0.0.0/16").overlaps(...)`で重なりを、`subnet_of(...)`で内側にあるかを確かめられます。

<!-- design:aws/13-net/01-requirements/cidr_plan.py -->
**`cidr_plan.py`の設計**

1. `overlaps(named)`：`[(名前, CIDR)]`から、重なっている組を`[(名前1, 名前2)]`で返す。
2. `usable(cidr, reserved)`：サブネットで使えるアドレスの数。
3. `next_free(supernet, used, prefix)`：`supernet`の中で、`used`と重ならない最初の`/prefix`。なければ`None`。
4. `check(plan)`：計画を見て、問題の説明のリストを返す。説明は、種類の名前で始める。
    - `OVERLAP`：社内・VPC・将来の分のどれか2つが重なる。VPCの中のサブネットどうしも見る
    - `OUTSIDE`：VPCが`supernet`の外、またはサブネットがVPCの外
    - `TOO_SMALL`：使えるアドレスが`hosts`より少ない
    - `ONE_AZ`：VPCのサブネットが1つのゾーンにしかない
5. `main`：問題と、次に使える`/16`を出す。問題があれば終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/13-net/01-requirements
python cidr_plan.py ../data/current.yml
```

```text
OVERLAP hq と factory が重なっている
OVERLAP hq と dev が重なっている
OVERLAP factory と dev が重なっている
OVERLAP trial と prod が重なっている
OUTSIDE dev（192.168.100.0/24）が supernet（172.16.0.0/12）の外にある
ONE_AZ trial のサブネットが1つのアベイラビリティゾーンにしかない
TOO_SMALL prod/app：251 個しか使えない（300 個ほしい）
TOO_SMALL prod/data：11 個しか使えない（20 個ほしい）
ONE_AZ prod のサブネットが1つのアベイラビリティゾーンにしかない
OVERLAP dev の app と app2 が重なっている
問題 10 件。次に使える /16：172.16.0.0/16
```

自分の`network.yml`では、問題が0件になるはずです。

```bash
python cidr_plan.py network.yml
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-NET-001-H2
```

!!! question "考えてみよう　`CA01-NET-001-Q1`"

    小野寺さんは「工場の機械のアドレスを全部`10.`に付け直せば、すっきりしますよね」と言いました。

    - 付け直すときに、良いことと困ることを挙げてください。
    - 今回、付け直さずに進められる理由は何ですか。

!!! question "考えてみよう　`CA01-NET-001-Q2`"

    閉域網（Direct Connect）が止まると、工場のデータがクラウドに届きません。

    - 予備の道としてVPNを足すとき、取引先との約束と費用で、何を確かめますか。
    - 予備の道を作らないなら、止まっている間のデータをどう守りますか。

## Claudeと答え合わせしよう

```text
CA01-NET-001-H1
network.yml を見て、九州の工場と、ステージングの環境が増えたときに困らないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - アドレスは、社内・クラウド・将来の分まで、重ならないように最初に決める
    - 重なりは、計画の範囲ではなく、実際に使っている範囲で確かめる
    - つなぎ方は、インターネットを通るか・費用・準備の期間で比べる
    - 出口を作らず、要るサービスにだけエンドポイントで道を作る

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `ValueError: ... has host bits set` | `10.16.1.0/16`のように、範囲の始まりになっていない。`10.16.0.0/16`に |
| 使えるアドレスの数が合わない | AWSは5つ、Google Cloudは4つ使う |
| 重なりを見落とす | 社内・VPC・将来の分を、1つのリストにまとめてから比べる |

!!! next "次のレッスン"

    次は、実際にVPCを作ります。出口のないサブネットからS3を使い、ゲートウェイ型エンドポイントの有無で何が変わるかを確かめます。
