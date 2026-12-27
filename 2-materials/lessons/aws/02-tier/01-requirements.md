---
id: CA01-TIER-001
title: 要件と設計：止まらないネットスーパー
level: クラウド
area: 3層のWebシステム
required: true
time_min: 180
cost: 無料（クラウドを使わない）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-23
sources:
  - title: "Amazon VPC pricing（NAT gateway・Regional NAT gateway）"
    url: "https://aws.amazon.com/vpc/pricing/"
  - title: "Regional NAT gateways for automatic multi-AZ expansion"
    url: "https://docs.aws.amazon.com/vpc/latest/userguide/nat-gateways-regional.html"
  - title: "Amazon RDS Multi-AZ deployments"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/Concepts.MultiAZSingleStandby.html"
  - title: "Restoring a DB instance to a specified time（Amazon RDS）"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html"
  - title: "AWS Well-Architected Framework: Reliability Pillar"
    url: "https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/welcome.html"
---

# 要件と設計：止まらないネットスーパー

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 「止まってよい時間」「失ってよいデータ」を、数字（稼働率、RPO）に置き換えられる
- 負荷試験の結果から、ゾーンが1つ止まっても山を受けられる台数を計算できる
- 2ゾーンと3ゾーン、NATの置き方を、費用と止まりにくさで比べ、選んだ理由を書ける

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/02-tier/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `aws/02-tier/01-requirements/requests.csv` | 最初からある（4週間の、1時間ごとの「1分あたりのリクエスト数」） |
| `aws/02-tier/01-requirements/load_test.yml`・`pricing.yml` | 最初からある（負荷試験の結果、AWSの料金） |
| `aws/02-tier/01-requirements/capacity.py` | 自分で作る（`CA01-TIER-001-H1`） |
| `aws/02-tier/01-requirements/design.yml` | 自分で作る（`CA01-TIER-001-H2`） |
| `aws/02-tier/01-requirements/architecture.drawio` | 自分で描く（`CA01-TIER-001-D1`） |

## 案件の場面

!!! case "まるやまスーパーからの相談"

    **PM 小野寺さん：** まるやまスーパーのネットスーパー、サーバーの電源が壊れて、夕方の3時間、注文が止まったそうよ。お詫びのクーポンで、かなりの損だったって。
    **先輩 真壁さん：** 1台のサーバーに、アプリもデータベースも載っている。どこが壊れても止まる作りだね。「何台あれば足りるか」「どこまで止まりにくくするか」「いくらかかるか」を、数字で決めよう。

## まず想像で構成図を描こう　`CA01-TIER-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `aws/02-tier/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「AWS」と検索し、「AWS 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py aws/02-tier/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、AWSの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 利用者のブラウザから、注文がデータベースに届くまで
    - 1台のサーバーや、1つのゾーンが止まっても、注文を受け続ける形
    - 担当者がサーバーに入る道と、サーバーが外へ出る道

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 利用者のブラウザは、HTTPSで**ALB**（公開サブネット）につなぐ
    2. ALBは、2つのゾーン（a・c）にいる**アプリのEC2**に、注文を振り分ける。EC2は、Auto Scalingで台数を保つ
    3. アプリのEC2は、**RDSの主**（PostgreSQL）に注文を書く。RDSは、インターネットから直接つながらない
    4. RDSの主は、別のゾーンにある**RDSの予備**に、同期で写す（マルチAZ）
    5. **担当者**は、SSHの鍵を使わず、**Session Manager**を通ってEC2に入る
    6. EC2は、**NATゲートウェイ**を通って外へ出る。データベースのパスワードは、**Secrets Manager**から読む

### 確かめる

```bash
cd 1-workspace
python check.py CA01-TIER-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CA01-TIER-001-D1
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
    - レジ係（アプリのサーバー）：何人いてもよい。1人休んでも、ほかのレジが受ける
    - 倉庫と帳簿（データベース）：1つしかない大事なもの。鍵をかけ、店の奥に置き、お客さんは直接入れない。帳簿は写しを別の建物に置く

    ゾーンは「同じ町の、別の建物」です。1つの建物が停電しても、もう1つの建物で営業を続けます。

    **例えが合わないところ：** 本物の店では、レジ係を増やすのに採用と研修が要りますが、クラウドでは数分で増やせます。その代わり、増やしている数分のあいだに受けられない注文が出ることがあります。

```mermaid
flowchart LR
  U["利用者"] --> ALB["ロードバランサー<br>（公開サブネット）"]
  subgraph AZa["ゾーンa"]
    A1["アプリ<br>（アプリのサブネット）"]
    DB1[("RDS 主")]
  end
  subgraph AZc["ゾーンc"]
    A2["アプリ<br>（アプリのサブネット）"]
    DB2[("RDS 予備")]
  end
  ALB --> A1
  ALB --> A2
  A1 --> DB1
  A2 --> DB1
  DB1 -. "同期で写す" .-> DB2
```

## 仕組みを知ろう

### 1. 要件を数字にする

| 要件 | 数字にすると | 設計への効き方 |
|---|---|---|
| R3：止まるのは年に9時間以内 | 稼働率 99.9%（1年 8,760時間 × 0.1% ≒ 8.8時間） | 1台・1ゾーンの故障で止まらない構成が要る |
| R4：直前5分より前の注文は戻せる | RPO（失ってよいデータの時間）5分 | 毎日のバックアップだけでは足りない。ポイントインタイムリカバリが要る |
| R2：夕方の山、土曜は1.5倍 | 1分あたりの最大リクエスト数 | 台数と、増やすタイミング |

RDSのドキュメントによると、RDSは取引の記録（トランザクションログ）を5分ごとにS3へ送ります。そのため、ふつうは直前の約5分前まで戻せます。R4にちょうど合います。

### 2. ゾーンが止まっても山を受ける台数

1台の能力を使い切る設計にすると、少し増えただけで遅くなります。`load_test.yml`の`target_utilization`（0.6）までしか使わない、と決めます。

さらに、**1つのゾーンが止まった瞬間にも山を受けられる**ように、「残りのゾーンだけで足りる台数」を、あらかじめ置いておきます。止まってから増やすと、新しいサーバーが動き出すまでの数分、注文を落とすからです。

```text
1台が使ってよい能力 = capacity_rpm × target_utilization
1つのゾーンの台数   = ceil( 山 ÷ ((ゾーンの数 − 1) × 1台が使ってよい能力) )
```

ゾーンを3つにすると、1つ止まっても残りは2つです。1つのゾーンに置く台数が減り、合計の台数も減ることがあります。

### 3. 外へ出る道（NAT）の選び方

アプリのサーバーは、パッケージの取得や、Secrets Managerからパスワードを読むために、外へ出ます。サーバーには公開IPを付けないので、NATかVPCエンドポイントを使います。

| 選択肢 | 1時間の費用（東京） | ゾーンが止まったら |
|---|---|---|
| ゾーン型のNATを1つ | 0.062ドル | NATのあるゾーンが止まると、**もう一方のゾーンのサーバーも外へ出られない** |
| ゾーン型のNATをゾーンごとに | 0.062ドル × ゾーンの数 | 止まらない。ルートテーブルをゾーンごとに作る手間がある |
| リージョナルNAT | 0.062ドル × 広がったゾーンの数 | 止まらない。サーバーのあるゾーンに自動で広がる。公開サブネットも要らない |
| インターフェース型のエンドポイント | 0.014ドル × エンドポイントの数 × ゾーンの数 | 止まらない。インターネットを通らない。使うサービスの数だけ要る |

リージョナルNATは、ゾーンごとにNATを作る手間をなくした、新しい形です。VPCの料金のページによると、NATが広がっている**ゾーンの数だけ時間の料金がかかります**。S3へのゲートウェイ型のエンドポイントは無料です。Amazon Linux 2023のパッケージはS3から来るため、置いておくとNATの処理量を減らせます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>アベイラビリティーゾーン（AZ） | 同じリージョンの中の、電源や建物が別になったデータセンターの集まり |
| <span class="term-star">★</span>RPO・RTO | 失ってよいデータの時間・止まってよい時間。障害の目標をこの2つで決める |
| ☆静的安定性（Static stability） | 障害が起きても、新しく何かを作らずに動き続けられること。予備の台数を先に置いておく |
| ☆Multi-AZ（RDS） | 別のゾーンに予備のデータベースを置き、同期で写しておく構成 |

!!! question "考えてみよう　`CA01-TIER-001-Q1`"

    森さんから、「夜はほとんど注文がないのに、ずっと4台動かすのはもったいない」と言われました。

    - ゾーンの停止に備えた台数を、夕方だけ置き、夜は減らす方法を考えてください（AWSの機能の名前を挙げてください）。
    - 「増えてから増やす（自動スケーリング）」だけで済ませると、どんな問題がありますか。

## 自分で書いてみよう　`CA01-TIER-001-H1`

**作るファイル：** `aws/02-tier/01-requirements/capacity.py`

<!-- design:aws/02-tier/01-requirements/capacity.py -->
**`capacity.py`の設計**

1. `load_requests(path)`：`requests.csv`を読み、`(日付, 時, rpm)`のリストを返す（時とrpmは整数）。
2. `peak_rpm(rows)`：いちばん多い`rpm`を返す。
3. `instances_per_az(peak, capacity_rpm, target_utilization, azs, survive_az_loss=True)`：
    - 1台が使ってよい能力 ＝ `capacity_rpm × target_utilization`
    - `survive_az_loss`がTrueなら、残りのゾーン（`azs − 1`）だけで山を受ける台数。Falseなら全部のゾーンで
    - 最低1台。ゾーンが1つで`survive_az_loss`なら`ValueError`
4. `nat_hours(option, azs, pricing)`：`zonal_single`・`regional`・`endpoints`（エンドポイント4つ × ゾーン）の1時間の費用。
5. `monthly_usd(total_instances, azs, nat_option, db_multi_az, pricing)`：月の費用の辞書。
    - キーは`ec2`・`alb`・`rds`・`network`。1か月は`hours_per_month`時間
6. `main`：2ゾーンと3ゾーン、3つのNATの選び方で、台数と月額（ドル・円）を表にする。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/02-tier/01-requirements
python capacity.py requests.csv load_test.yml pricing.yml
```

模範解答の出力です。

```text
山：1分あたり 2,652 リクエスト／1台が使ってよい能力：2,340
 ゾーン  1ゾーン  合計  外への道               月額$      月額円
   2     2   4  zonal_single     131.0   20,310
   2     2   4  regional         176.3   27,326
   2     2   4  endpoints        167.5   25,968
   3     1   3  zonal_single     123.2   19,088
   3     1   3  regional         213.7   33,119
   3     1   3  endpoints        200.5   31,082
```

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-TIER-001-H1
```

## 自分で書いてみよう　`CA01-TIER-001-H2`

**作るファイル：** `aws/02-tier/01-requirements/design.yml`

<!-- design:aws/02-tier/01-requirements/design.yml -->
**`design.yml`の設計**

1. `availability`：`azs`（ゾーンの数）と`survive_az_loss`。
2. `compute`：
    - `service`・`instance_type`・`per_az_at_peak`（山のときの1ゾーンの台数）
    - `min_offpeak`・`scheduled_scaling`・`access`（`session_manager`）
3. `network`：
    - `subnets`（`public`・`app`・`db`）と`db_route_to_internet`
    - `egress`（`regional_nat`・`zonal_nat_per_az`・`endpoints`のどれか）と`egress_reason`
    - `s3_gateway_endpoint`
4. `database`：
    - `service`・`engine`・`multi_az`・`publicly_accessible`
    - `backup_retention_days`・`point_in_time_recovery`・`maintenance_window_jst`
5. `secrets.db_password`：`secrets_manager`。
6. `cost`：`monthly_jpy`（H1の結果）と`within_budget`。
7. `rejected`：採らなかった案を3つ以上（`option`と`reason`）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-TIER-001-H2
```

!!! question "考えてみよう　`CA01-TIER-001-Q2`"

    `load_test.yml`の`notes`には、「データベースのCPUが64%まで上がった。アプリはリクエストごとにTLSで接続し直している」とあります。

    - 夕方の山が今の2倍になったら、アプリのサーバーを増やすだけで足りますか。どこが先に限界になりそうですか。
    - アプリを大きく作り直さずに、データベースの負担を減らす方法を2つ挙げてください。

## Claudeと答え合わせしよう

```text
CA01-TIER-001-H2
design.yml を見て、要件（R1〜R9）に合っていないところや、理由が足りないところを指摘してください。
```

!!! essential "ここが大事"

    - 「止まらない」「失わない」を、稼働率とRPOの数字にしてから設計する
    - ゾーンが止まった瞬間にも山を受けられる台数を、先に置いておく（静的安定性）
    - 安い構成が、要件に合わないことがある（ゾーン型のNATを1つだけ、など）。費用と止まりにくさを並べて選ぶ

!!! next "次のレベル"

    次のレッスンでは、コンソールで3層のネットワーク（VPC・サブネット・ルートテーブル・セキュリティグループ）を作り、スクリプトで設計どおりかを確かめます。
