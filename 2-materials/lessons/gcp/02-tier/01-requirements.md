---
id: CG01-TIER-001
title: 要件と設計：止まらないネットスーパー
level: クラウド
area: 3層のWebシステム
required: true
time_min: 180
cost: 無料（クラウドを使わない）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Cloud NAT pricing"
    url: "https://cloud.google.com/nat/pricing"
  - title: "About high availability（Cloud SQL for PostgreSQL）"
    url: "https://cloud.google.com/sql/docs/postgres/high-availability"
  - title: "Instance settings（Cloud SQL for PostgreSQL・共有コア）"
    url: "https://cloud.google.com/sql/docs/postgres/instance-settings"
  - title: "Use point-in-time recovery（Cloud SQL for PostgreSQL）"
    url: "https://cloud.google.com/sql/docs/postgres/backup-recovery/pitr"
  - title: "About regional MIGs（Compute Engine）"
    url: "https://cloud.google.com/compute/docs/instance-groups/regional-migs"
  - title: "Scaling based on schedules（Compute Engine）"
    url: "https://cloud.google.com/compute/docs/autoscaler/scaling-schedules"
  - title: "Cloud Billing Catalog API（SKU の料金）"
    url: "https://cloud.google.com/billing/docs/reference/rest/v1/services.skus/list"
---

# 要件と設計：止まらないネットスーパー

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 「止まってよい時間」「失ってよいデータ」を、数字（稼働率、RPO）に置き換えられる
- 負荷試験の結果から、ゾーンが1つ止まっても山を受けられるVMの台数を計算できる
- 2ゾーンと3ゾーン、外へ出る道の選び方を、費用と止まりにくさで比べ、選んだ理由を書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/02-tier/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/02-tier/01-requirements/requests.csv` | 最初からある（4週間の、1時間ごとの「1分あたりのリクエスト数」） |
| `gcp/02-tier/01-requirements/load_test.yml`・`pricing.yml` | 最初からある（負荷試験の結果、Google Cloudの東京リージョンの料金） |
| `gcp/02-tier/01-requirements/capacity.py` | 自分で作る（`CG01-TIER-001-H1`） |
| `gcp/02-tier/01-requirements/design.yml` | 自分で作る（`CG01-TIER-001-H2`） |
| `gcp/02-tier/01-requirements/architecture.drawio` | 自分で描く（`CG01-TIER-001-D1`） |

## 案件の場面

!!! case "まるやまスーパーからの相談"

    **PM 小野寺さん：** まるやまスーパーのネットスーパー、サーバーの電源が壊れて、夕方の3時間、注文が止まったそうよ。お詫びのクーポンで、かなりの損だったって。
    **先輩 真壁さん：** 1台のサーバーに、アプリもデータベースも載っている。どこが壊れても止まる作りだね。「何台あれば足りるか」「どこまで止まりにくくするか」「いくらかかるか」を、数字で決めよう。

## まず想像で構成図を描こう　`CG01-TIER-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `gcp/02-tier/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「Google」と検索し、「Google Cloud Platform 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py gcp/02-tier/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、Google Cloudの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 利用者のブラウザから、注文がデータベースに届くまで
    - 1台のサーバーや、1つのゾーンが止まっても、注文を受け続ける形
    - 担当者がサーバーに入る道と、サーバーが外へ出る道

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 利用者のブラウザは、HTTPSで**外部アプリケーションロードバランサー**につなぐ
    2. ロードバランサーは、3つのゾーンにいる**アプリのVM**（リージョンのMIG）に、注文を振り分ける
    3. アプリのVMは、プライベートIPだけで**Cloud SQLの主**（PostgreSQL）に注文を書く
    4. Cloud SQLの主は、別のゾーンにある**Cloud SQLの予備**に、同期で写す（REGIONAL）
    5. **担当者**は、SSHの鍵を配らず、**IAP**とOS Loginを通ってVMに入る
    6. VMは外部IPを持たず、**Cloud NAT**を通って外へ出る。データベースのパスワードは、**Secret Manager**から読む

### 確かめる

```bash
cd 1-workspace
python check.py CG01-TIER-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CG01-TIER-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    3層の構成は、**スーパーの店舗**に似ています。

    - 入口（ロードバランサー）：お客さんを、空いているレジに案内する
    - レジ係（アプリのVM）：何人いてもよい。1人休んでも、ほかのレジが受ける
    - 倉庫と帳簿（データベース）：1つしかない大事なもの。鍵をかけ、店の奥に置き、お客さんは直接入れない。帳簿は写しを別の建物に置く

    ゾーンは「同じ町の、別の建物」です。1つの建物が停電しても、ほかの建物で営業を続けます。

    **例えが合わないところ：** 本物の店では、レジ係を増やすのに採用と研修が要りますが、クラウドでは数分で増やせます。その代わり、増やしている数分のあいだに受けられない注文が出ることがあります。

```mermaid
flowchart LR
  U["利用者"] --> LB["外部アプリケーション<br>ロードバランサー（グローバル）"]
  subgraph R["asia-northeast1（リージョンのMIG）"]
    subgraph Za["ゾーンa"]
      A1["アプリのVM"]
    end
    subgraph Zb["ゾーンb"]
      A2["アプリのVM"]
    end
    subgraph Zc["ゾーンc"]
      A3["アプリのVM"]
    end
  end
  LB --> A1
  LB --> A2
  LB --> A3
  A1 --> DB1[("Cloud SQL 主")]
  A2 --> DB1
  A3 --> DB1
  DB1 -. "同期で写す" .-> DB2[("Cloud SQL 予備<br>（別のゾーン）")]
```

## 仕組みを知ろう

### 1. 要件を数字にする

| 要件 | 数字にすると | 設計への効き方 |
|---|---|---|
| R3：止まるのは年に9時間以内 | 稼働率 99.9%（1年 8,760時間 × 0.1% ≒ 8.8時間） | 1台・1ゾーンの故障で止まらない構成が要る |
| R4：直前5分より前の注文は戻せる | RPO（失ってよいデータの時間）5分 | 毎日のバックアップだけでは足りない。ポイントインタイムリカバリが要る |
| R2：夕方の山、土曜は1.5倍 | 1分あたりの最大リクエスト数 | 台数と、増やすタイミング |

Cloud SQLのポイントインタイムリカバリは、バックアップに、取引の記録（ログ）を足して、**指定した時刻の状態**を新しいインスタンスに作ります。毎日のバックアップだけだと、最悪で1日分の注文を失います。

### 2. ゾーンが止まっても山を受ける台数

1台の能力を使い切る設計にすると、少し増えただけで遅くなります。`load_test.yml`の`target_utilization`（0.6）までしか使わない、と決めます。

さらに、**1つのゾーンが止まった瞬間にも山を受けられる**ように、「残りのゾーンだけで足りる台数」を、あらかじめ置いておきます。止まってから増やすと、新しいVMが動き出すまでの数分、注文を落とすからです。

```text
1台が使ってよい能力 = capacity_rpm × target_utilization
1つのゾーンの台数   = ceil( 山 ÷ ((ゾーンの数 − 1) × 1台が使ってよい能力) )
```

ゾーンを3つにすると、1つ止まっても残りは2つです。1つのゾーンに置く台数が減り、合計の台数も減ることがあります。リージョンの**マネージドインスタンスグループ**（MIG）は、既定で3つのゾーンに均等にVMを置きます。

`load_test.yml`は、以前の案件で、別のクラウドの同じくらいの大きさのサーバーで測った値です。Google Cloudのe2-smallで同じ数が出るとは限りません。見積もりはこの値で進め、作ったら同じ方法で測り直します。「借りてきた数字」には、そう書いておくのが大事です。

### 3. 外へ出る道の選び方

アプリのVMは、OSのパッケージを取るために、インターネットへ出ます。Secret ManagerなどのGoogleのAPIへは、**限定公開のGoogleアクセス**を有効にすれば、外部IPがなくても届きます。

| 選択肢 | 1時間の費用（東京） | 気をつけること |
|---|---|---|
| Cloud NAT | 0.0014ドル × VMの台数（32台まで）＋ NATの外部IP 0.005ドル | リージョンの部品なので、1つのゾーンが止まっても外へ出られる |
| VMごとに外部IP | 0.005ドル × VMの台数 | VMがインターネットから見える。ファイアウォールのまちがいが、そのまま穴になる |
| 外へ出ない（限定公開のGoogleアクセスだけ） | 0ドル | パッケージを先にイメージへ入れておく必要がある。更新の手順が増える |

料金は、Cloud Billing Catalog API（SKUの一覧）で調べた値です。Cloud NATは、使うVMの台数で料金が決まり、ゾーンの数では増えません。

### 4. データベースの大きさと、SLA

Cloud SQLの`db-f1-micro`や`db-g1-small`は、**共有コア**（ほかの利用者とCPUを分け合う）の種類です。いちばん安い一方で、ドキュメントには、Cloud SQLのSLAの対象外で、本番には使わないよう書かれています。お客さまの注文を預かる本番では、専用コア（例：1 vCPU・3.75GiB）を選びます。03の練習では、費用を抑えるために`db-f1-micro`を使いますが、「本番では変える」と設計に書いておきます。

高可用性構成（`availability_type = REGIONAL`）では、主と予備を同じリージョンの別のゾーンに置き、データを同期で写します。主のゾーンが止まると、予備に切り替わります。費用は、ゾーンの構成の約2倍です。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>ゾーン | 同じリージョンの中の、電源や設備が別になった場所。東京リージョンには3つある |
| <span class="term-star">★</span>RPO・RTO | 失ってよいデータの時間・止まってよい時間。障害の目標をこの2つで決める |
| ☆静的安定性（Static stability） | 障害が起きても、新しく何かを作らずに動き続けられること。予備の台数を先に置いておく |
| ☆マネージドインスタンスグループ（MIG） | 同じテンプレートから作ったVMの集まり。台数の維持・作り直し・増減をまかせられる |
| ☆高可用性構成（Cloud SQL） | 別のゾーンに予備のデータベースを置き、同期で写しておく構成 |

!!! question "考えてみよう　`CG01-TIER-001-Q1`"

    森さんから、「夜はほとんど注文がないのに、ずっと3台動かすのはもったいない。夜だけ1台にできませんか」と言われました。

    - 夜（0〜6時）だけ1台にすると、月にいくら下がりますか。R3と比べて、勧めますか。
    - 逆に、山が伸びて夕方の前に台数を増やしたくなったとき、使えるGoogle Cloudの機能は何ですか。「増えてから増やす（自動スケーリング）」だけで済ませると、どんな問題がありますか。

## 自分で書いてみよう　`CG01-TIER-001-H1`

**作るファイル：** `gcp/02-tier/01-requirements/capacity.py`

<!-- design:gcp/02-tier/01-requirements/capacity.py -->
**`capacity.py`の設計**

1. `load_requests(path)`：`requests.csv`を読み、`(日付, 時, rpm)`のリストを返す（時とrpmは整数）。
2. `peak_rpm(rows)`：いちばん多い`rpm`を返す。
3. `instances_per_zone(peak, capacity_rpm, target_utilization, zones, survive_zone_loss=True)`：
    - 1台が使ってよい能力 ＝ `capacity_rpm × target_utilization`
    - `survive_zone_loss`がTrueなら、残りのゾーン（`zones − 1`）だけで山を受ける台数。Falseなら全部のゾーンで
    - 最低1台。ゾーンが1つで`survive_zone_loss`なら`ValueError`
4. `vm_hour(machine_type, pricing)`：vCPUの割合 × 単価 ＋ メモリー × 単価。
5. `egress_hours(option, total_instances, pricing)`：`cloud_nat`・`external_ip`・`pga_only`の1時間の費用。
    - Cloud NATは、VMの台数（32台で頭打ち）ぶんと、NATの外部IP 1つ
6. `monthly_usd(total_instances, egress_option, db_ha, pricing, machine_type="e2-small")`：月の費用の辞書。
    - キーは`compute`・`lb`・`cloud_sql`・`network`。1か月は`hours_per_month`時間
    - Cloud SQLは専用コア（1 vCPU・3.75GiB）。`db_ha`なら`regional`の単価
7. `main`：2ゾーンと3ゾーン、3つの外への道で、台数と月額（ドル・円）を表にする。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/02-tier/01-requirements
python capacity.py requests.csv load_test.yml pricing.yml
```

模範解答の出力です。

```text
山：1分あたり 2,652 リクエスト／1台が使ってよい能力：2,340
 ゾーン  1ゾーン  合計  外への道             月額$      月額円
   2     2   4  cloud_nat      217.0   33,630
   2     2   4  external_ip    223.8   34,694
   2     2   4  pga_only       209.2   32,431
   3     1   3  cloud_nat      200.3   31,040
   3     1   3  external_ip    204.5   31,696
   3     1   3  pga_only       193.5   29,999
```

いちばん大きいのはCloud SQL（月に約128ドル）です。外への道の違いは、月に数百円から千円ほどしかありません。費用だけで選ばず、守りと手間で選べる、ということが数字から読み取れます。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-TIER-001-H1
```

## 自分で書いてみよう　`CG01-TIER-001-H2`

**作るファイル：** `gcp/02-tier/01-requirements/design.yml`

<!-- design:gcp/02-tier/01-requirements/design.yml -->
**`design.yml`の設計**

1. `availability`：`zones`（ゾーンの数）と`survive_zone_loss`。
2. `compute`：
    - `service`（`regional_mig`）・`machine_type`・`per_zone_at_peak`（山のときの1ゾーンの台数）
    - `min_instances`・`autoscaling`・`autohealing`
    - `access`（`os_login_iap`）と`external_ip`（`false`）
3. `network`：
    - `vpc`（`custom`）・`subnets`・`db_connectivity`（`private_service_access`）
    - `egress`（`cloud_nat`か`pga_only`）と`egress_reason`
    - `private_google_access`
4. `database`：
    - `service`・`engine`・`tier`・`availability_type`・`public_ip`
    - `backup_retention_days`・`point_in_time_recovery`・`maintenance_window_jst`
5. `secrets.db_password`：`secret_manager`。
6. `cost`：`monthly_jpy`（H1の結果）と`within_budget`。
7. `rejected`：採らなかった案を3つ以上（`option`と`reason`）。
<!-- /design -->

Cloud SQLのメンテナンスの時間は、gcloudやAPIではUTCで指定します。R9の「日本時間0〜6時」は、UTCでは前の日の15〜21時です。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-TIER-001-H2
```

!!! question "考えてみよう　`CG01-TIER-001-Q2`"

    `load_test.yml`の`notes`には、「データベースのCPUが64%まで上がった。アプリはリクエストごとにTLSで接続し直している」とあります。

    - 夕方の山が今の2倍になったら、アプリのVMを増やすだけで足りますか。どこが先に限界になりそうですか。
    - アプリを大きく作り直さずに、データベースの負担を減らす方法を2つ挙げてください。

## Claudeと答え合わせしよう

```text
CG01-TIER-001-H2
design.yml を見て、要件（R1〜R9）に合っていないところや、理由が足りないところを指摘してください。
```

!!! essential "ここが大事"

    - 「止まらない」「失わない」を、稼働率とRPOの数字にしてから設計する
    - ゾーンが止まった瞬間にも山を受けられる台数を、先に置いておく（静的安定性）
    - 安い種類が、要件に合わないことがある（共有コアのデータベースは、SLAの対象外）。費用と止まりにくさを並べて選ぶ
    - 借りてきた数字（別の環境の負荷試験）は、作ったあとで測り直す

!!! next "次のレベル"

    次のレッスンでは、コンソールでネットワーク（VPC・サブネット・ファイアウォールのルール・Cloud SQLへの道）を作り、スクリプトで設計どおりかを確かめます。
