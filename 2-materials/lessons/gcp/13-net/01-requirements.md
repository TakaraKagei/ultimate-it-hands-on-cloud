---
id: CG01-NET-001
title: ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前
level: クラウド
area: ネットワーク
required: true
time_min: 150
cost: 無料（手元で設計とプログラムを書く）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-24
sources:
  - title: "Subnets（予約されるアドレス・自動モードの範囲）"
    url: "https://cloud.google.com/vpc/docs/subnets"
  - title: "Private Google Access"
    url: "https://cloud.google.com/vpc/docs/private-google-access"
  - title: "Cloud Interconnect pricing"
    url: "https://cloud.google.com/network-connectivity/docs/interconnect/pricing"
  - title: "Cloud VPN pricing"
    url: "https://cloud.google.com/network-connectivity/docs/vpn/pricing"
  - title: "Cloud DNS pricing"
    url: "https://cloud.google.com/dns/pricing"
  - title: "RFC 1918: Address Allocation for Private Internets"
    url: "https://www.rfc-editor.org/rfc/rfc1918"
---

# ネットワークの設計：アドレスの計画・閉じたつなぎ方・名前

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 社内とクラウドで重ならない、将来の分も考えたアドレスの計画を作れる
- 工場とクラウドのつなぎ方を、インターネットを通るか・費用・準備の期間で比べられる
- 外のIPアドレスを持たないサーバーからGoogleのサービスを使う仕組みと、社内だけの名前を設計できる
- アドレスの計画の誤りを、プログラムで見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/13-net/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/13-net/data/current.yml` | 最初からある（長谷川さんが書いた、いまの計画） |
| `gcp/13-net/01-requirements/network.yml` | 自分で作る（`CG01-NET-001-H1`） |
| `gcp/13-net/01-requirements/cidr_plan.py` | 自分で作る（`CG01-NET-001-H2`） |
| `gcp/13-net/01-requirements/architecture.drawio` | 自分で描く（`CG01-NET-001-D1`） |

## 案件の場面

!!! case "工場のデータは、インターネットに出したくない"

    **情報システム課 長谷川さん：** 工場の機械のデータをクラウドに集めたいんです。でも、取引先との約束で、インターネットは通せません。
    **設備担当 小野寺さん：** 工場の機械は200台あります。アドレスを変えるのは、できれば避けたいです。
    **先輩 真壁さん：** まず、アドレスの地図を作ろう。重なっていると、あとから直すのがいちばん大変なんだ。

`hearing.md`を読んでから進みます。

## まず想像で構成図を描こう　`CG01-NET-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/13-net/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/13-net/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 工場の機械のデータが、インターネットを通らずに、クラウドの本番の環境に届くまで
    - 本番の環境のサーバーが、出口を持たずに、ストレージなどのサービスを使う道
    - 社内と重ならないアドレスの計画と、サーバーを名前で呼ぶ仕組み

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. **本社**（192.168.1.0/24）と**工場**（192.168.10.0/24）は、通信会社の閉域網でつながっている
    2. 工場は、**Partner Interconnect**（50Mbps）で、Google Cloudの**本番VPC**につなぐ。インターネットは通らない
    3. 本番VPCのサブネット（app 10.16.0.0/22）の**生産管理のサーバー**は、外のIPアドレスを持たない。Cloud NATも置かない
    4. サーバーは、限定公開のGoogleアクセスで、**Cloud Storage**を使う
    5. サーバーの名前（api.factory.yamabiko.internal）は、**Cloud DNSの限定公開ゾーン**で引く
    6. **開発VPC**（app 10.17.0.0/22）は、本番とつながない。クラウドは10.16.0.0/12の中だけを使う

### 確かめる

```bash
cd 1-workspace
python check.py CG01-NET-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-NET-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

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
  subgraph GC["Google Cloud（10.16.0.0/12 の中だけ）"]
    PROD["本番 VPC<br>app 10.16.0.0/22"]
    DEV["開発 VPC<br>app 10.17.0.0/22"]
    GCS["Cloud Storage"]
  end
  FA -- "Partner Interconnect<br>（インターネットを通らない）" --> PROD
  HQ --- FA
  PROD -- "限定公開の<br>Google アクセス" --> GCS
  DEV -. "つながない" .- PROD
```

## 仕組みを知ろう

### 1. アドレスの計画

社内やクラウドの中では、RFC 1918で決められた「プライベートなアドレス」を使います。`10.0.0.0/8`・`172.16.0.0/12`・`192.168.0.0/16`の3つです。

Google CloudのVPCは、世界で1つの入れ物です。VPCそのものには範囲がなく、**サブネットごと**に範囲を決めます。サブネットはリージョンの中のすべてのゾーンにまたがるので、AWSのように「ゾーンごとにサブネットを作る」必要はありません。

| 決めること | このシステムでは | 理由 |
|---|---|---|
| クラウド全体の範囲 | `10.16.0.0/12` | 社内の`192.168`とも、自動モードの範囲（`10.128.0.0/9`）とも重ならない |
| VPCごとに使う範囲 | `/16`ずつ | サブネットを足すときに、どこから取るか迷わない |
| サブネット | 本番のアプリは`/22` | 300台を置ける。1つでリージョンのすべてのゾーンに使える |
| 将来の分 | ステージング・共有・九州用 | まだ作らないが、ほかに使わないと決めておく |

Google Cloudは、サブネットごとに4つのアドレスを使います。`/24`（256個）なら、使えるのは252個です。

### 2. 自動モードの`default`ネットワーク

プロジェクトを作ると、`default`という自動モードのVPCも作られることがあります。自動モードは、`10.128.0.0/9`の中から、リージョンごとにサブネットを勝手に作ります。ファイアウォールの規則も、最初から広く開いています。

社内とつなぐ本番では、範囲を自分で決める**カスタムモード**のVPCを作ります。

### 3. 重なりを、使っている範囲で見る

長谷川さんのメモでは、本社も工場も`192.168.0.0/16`です。そのままでは重なります。ただ、実際に使っているのは本社が`192.168.1.0/24`、工場が`192.168.10.0/24`で、重なっていません。

ルートを`/16`で書くと、どちらに送るか決められません。使っている`/24`で書けば、アドレスを付け直さずにつなげます。九州の工場には、先に`192.168.20.0/24`を割り当ててもらいます。

### 4. 工場からクラウドへのつなぎ方

| つなぎ方 | インターネット | 月の費用（東京） | 準備 | 合うとき |
|---|---|---|---|---|
| HA VPN（2本のトンネル） | 通る（暗号化） | 約16,400円（1本1時間$0.075） | 1日 | 早くつなぎたい。インターネットを通してもよい |
| Partner Interconnect（50Mbps） | 通らない | 約5,900円（1時間$0.05417）と通信会社の料金 | 2〜4週間 | 閉域網がすでにある。インターネットを通せない |
| HTTPSでインターネットから | 通る | 0円 | すぐ | 工場からインターネットに出られる |

やまびこ製作所は、すでに通信会社の閉域網を使っています。その閉域網からGoogle Cloudにつなぐ Partner Interconnect が、約束にも合い、費用も小さくなります。機械のデータは、200台が1秒に1件ずつ送っても1Mbpsに届かないので、50Mbpsで足ります。Interconnectで入ってくるデータは無料、出ていくデータは1GiBあたり$0.042です。

### 5. VPCどうしをつなぐか

開発から本番へ道があると、開発の誤りが本番に届きます。今回は本番だけを工場とつなぎ、開発はつなぎません。VPCや拠点が増えたら、Network Connectivity Center（ハブ）にまとめることを考えます。

### 6. 外に出ずに、Googleのサービスを使う

| 仕組み | 何をするか | 費用 |
|---|---|---|
| 限定公開のGoogleアクセス | 外のIPアドレスがないサーバーから、Cloud StorageなどのGoogleのAPIを使える。サブネットごとの設定 | 無料 |
| Private Service Connectのエンドポイント | 決まった内側のIPアドレスで、GoogleのAPIを呼ぶ入口 | 1つ1時間$0.01 |
| Cloud NAT | インターネット全体への出口 | 1時間と、データの量で課金 |

出口（Cloud NAT）を作らなければ、サーバーからインターネットへは出られません。限定公開のGoogleアクセスで、Googleのサービスにだけ道を作ります。

### 7. 社内だけの名前

`api.factory.yamabiko.internal`のような名前は、Cloud DNSの限定公開ゾーンで作ります。選んだVPCの中からだけ引けます。月に1ゾーン$0.20（時間で割って課金）です。名前が少ないうちは、社内のDNSには手で登録します。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>CIDR | `10.16.0.0/16`のように、アドレスの範囲を「始まり/固定する桁の数」で書く書き方 |
| <span class="term-star">★</span>プライベートなアドレス | 社内やクラウドの中だけで使うアドレス（RFC 1918） |
| ☆カスタムモード | サブネットとその範囲を、自分で決めるVPCの作り方 |
| ☆Partner Interconnect | 通信会社の回線で、インターネットを通らずにGoogle Cloudへつなぐ仕組み |
| ☆限定公開のGoogleアクセス | 外のIPアドレスがないサーバーから、GoogleのAPIを使えるようにするサブネットの設定 |

## 自分で書いてみよう　`CG01-NET-001-H1`

**作るファイル：** `gcp/13-net/01-requirements/network.yml`

<!-- design:gcp/13-net/01-requirements/network.yml -->
**`network.yml`の設計**

1. `sites`：本社と工場の、実際に使っている範囲。`onprem_overlap_note`に、重なりをどう扱うか。
2. `cloud`：
    - `supernet`（クラウド全体の範囲）と`reserved_per_subnet: 4`
    - `vpcs`：`name`・`mode: custom`・`cidr`（このVPCに使う範囲）・`subnets`（`name`・`cidr`・`region`・`hosts`・`private_google_access`）
    - `reserved_for_future`：将来の環境と拠点の分（2つ以上）
3. `connectivity`：
    - `factory_to_cloud`：`options`（3つ以上。`name`・`internet`・`monthly_yen`・`lead_time`・`note`）、`choice`・`reason`・`backup`
    - `between_vpcs`（今と将来）、`dev_to_prod: false`
4. `private_service_access`：`private_google_access`・`psc_endpoints`・`cloud_nat`。
5. `dns`：`private_zone`・`records`・社内からの引き方。
6. `cost_yen_per_month`：項目ごとの金額。合計が`budget_yen_per_month`に入ること。
7. `not_doing`：今回しないことと理由（2つ以上）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-NET-001-H1
```

## 計画の誤りを見つけよう　`CG01-NET-001-H2`

**作るファイル：** `gcp/13-net/01-requirements/cidr_plan.py`

Pythonの`ipaddress`を使います。`ip_network("10.0.0.0/16").overlaps(...)`で重なりを、`subnet_of(...)`で内側にあるかを確かめられます。

<!-- design:gcp/13-net/01-requirements/cidr_plan.py -->
**`cidr_plan.py`の設計**

1. `overlaps(named)`：`[(名前, CIDR)]`から、重なっている組を`[(名前1, 名前2)]`で返す。
2. `usable(cidr, reserved)`：サブネットで使えるアドレスの数。
3. `next_free(supernet, used, prefix)`：`supernet`の中で、`used`と重ならない最初の`/prefix`。なければ`None`。
4. `check(plan)`：計画を見て、問題の説明のリストを返す。説明は、種類の名前で始める。
    - `AUTO_RANGE`：`supernet`が自動モードの範囲（`10.128.0.0/9`）と重なる
    - `OVERLAP`：社内・VPC・将来の分のどれか2つが重なる。VPCの中のサブネットどうしも見る
    - `OUTSIDE`：VPCが`supernet`の外、またはサブネットがVPCの範囲の外
    - `AUTO_MODE`：VPCが自動モード
    - `TOO_SMALL`：使えるアドレスが`hosts`より少ない
    - `NO_PGA`：サブネットで限定公開のGoogleアクセスが無効
5. `main`：問題と、次に使える`/16`を出す。問題があれば終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/13-net/01-requirements
python cidr_plan.py ../data/current.yml
```

```text
AUTO_RANGE supernet（10.0.0.0/8）が、自動モードの範囲（10.128.0.0/9）と重なっている
OVERLAP hq と factory が重なっている
OVERLAP hq と dev が重なっている
OVERLAP factory と dev が重なっている
OVERLAP default と prod が重なっている
OUTSIDE dev（192.168.100.0/24）が supernet（10.0.0.0/8）の外にある
AUTO_MODE default が自動モード。範囲を自分で決められない
NO_PGA default/default で限定公開の Google アクセスが無効
TOO_SMALL prod/app：252 個しか使えない（300 個ほしい）
TOO_SMALL prod/data：12 個しか使えない（20 個ほしい）
NO_PGA prod/data で限定公開の Google アクセスが無効
OVERLAP dev の app と app2 が重なっている
問題 12 件。次に使える /16：10.0.0.0/16
```

自分の`network.yml`では、問題が0件になるはずです。

```bash
python cidr_plan.py network.yml
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-NET-001-H2
```

!!! question "考えてみよう　`CG01-NET-001-Q1`"

    小野寺さんは「工場の機械のアドレスを全部`10.`に付け直せば、すっきりしますよね」と言いました。

    - 付け直すときに、良いことと困ることを挙げてください。
    - 今回、付け直さずに進められる理由は何ですか。

!!! question "考えてみよう　`CG01-NET-001-Q2`"

    閉域網（Partner Interconnect）が止まると、工場のデータがクラウドに届きません。

    - 予備の道としてHA VPNを足すとき、取引先との約束と費用で、何を確かめますか。
    - 予備の道を作らないなら、止まっている間のデータをどう守りますか。

## Claudeと答え合わせしよう

```text
CG01-NET-001-H1
network.yml を見て、九州の工場と、ステージングの環境が増えたときに困らないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - アドレスは、社内・クラウド・将来の分まで、重ならないように最初に決める
    - 本番は、範囲を自分で決めるカスタムモードのVPCで作る
    - つなぎ方は、インターネットを通るか・費用・準備の期間で比べる
    - 出口を作らず、限定公開のGoogleアクセスでGoogleのサービスにだけ道を作る

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `ValueError: ... has host bits set` | `10.16.1.0/16`のように、範囲の始まりになっていない。`10.16.0.0/16`に |
| 使えるアドレスの数が合わない | Google Cloudは4つ、AWSは5つ使う |
| 重なりを見落とす | 社内・VPC・将来の分を、1つのリストにまとめてから比べる |

!!! next "次のレッスン"

    次は、実際にVPCを作ります。外のIPアドレスを持たないサーバーからCloud Storageを使い、限定公開のGoogleアクセスの有無で何が変わるかを確かめます。
