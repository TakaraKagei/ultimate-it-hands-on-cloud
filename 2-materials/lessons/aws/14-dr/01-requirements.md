---
id: CA01-DR-001
title: 災害対策の設計：RPO・RTOと、4つの作り方
level: クラウド
area: 災害対策
required: true
time_min: 150
cost: 無料（手元で設計とプログラムを書く）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Disaster recovery options in the cloud（AWS のホワイトペーパー）"
    url: "https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html"
  - title: "Restoring a DB instance to a specified time（RDS の PITR）"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html"
  - title: "AWS Backup Vault Lock"
    url: "https://docs.aws.amazon.com/aws-backup/latest/devguide/vault-lock.html"
  - title: "S3 Object Lock"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html"
  - title: "S3 Replication Time Control"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/replication-time-control.html"
  - title: "国税庁 No.5930 帳簿書類等の保存期間"
    url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/hojin/5930.htm"
---

# 災害対策の設計：RPO・RTOと、4つの作り方

## このページでできるようになること

- 要件から構成図を描き、AIのレビューを手がかりに直せる
- 起きることごとに、RPO（どこまで戻すか）とRTO（何分で再開するか）を決められる
- 4つの作り方を、RPO・RTO・費用で比べて選べる
- 操作ミス・災害・乗っ取りのそれぞれで、どのバックアップが使えるかを説明できる
- 計画の誤りを、プログラムで見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/14-dr/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `aws/14-dr/data/current.yml` | 最初からある（中津さんが書いた、いまの計画） |
| `aws/14-dr/01-requirements/dr.yml` | 自分で作る（`CA01-DR-001-H1`） |
| `aws/14-dr/01-requirements/dr_plan.py` | 自分で作る（`CA01-DR-001-H2`） |
| `aws/14-dr/01-requirements/architecture.drawio` | 自分で描く（`CA01-DR-001-D1`） |

## 案件の場面

!!! case "9時間分の入力が消えました"

    **代表 伊呂波さん：** 先月、1社分の仕訳が消えました。毎晩のバックアップから戻したら、その日の入力が全部なくなって、お客さまに入れ直してもらいました。
    **開発リーダー 中津さん：** 戻すのに4時間かかって、その間、全社が使えませんでした。
    **先輩 真壁さん：** 「バックアップがある」だけでは足りないんだ。何が起きたら、どこまで、何分で戻すかを決めてから、作り方を選ぼう。

`hearing.md`を読んでから進みます。

## まず想像で構成図を描こう　`CA01-DR-001-D1`

仕組みを学ぶ前に、頭の中にある構成を、図にしてみます。まちがえてかまいません。描いた図はClaudeにレビューしてもらって直し、**この章で作るアーキテクチャ**として、章の最後まで使います。

**作るファイル：** `aws/14-dr/01-requirements/architecture.drawio`

!!! tip "draw.ioの使い方"

    使い方は、01章の「[まず想像で構成図を描こう](../01-web/01-requirements.md)」にまとめてあります。アイコンは、左下の「その他の図形」で「AWS」と検索し、「AWS 2026」をオンにします。図形には役割の分かる名前を付け、矢印の両端を図形につなぎます。AIに見えている形は、`python diagram.py aws/14-dr/01-requirements/architecture.drawio`で確かめられます。

### 描くもの

描き方は2つから選べます。何も見ずに描きたい人は、1つめのタブだけを読もう。

=== "要件から描く"

    `hearing.md`の要件を満たす、AWSの構成図を描こう。次の流れが、図から読み取れるようにします。

    - 仕訳のデータベースを、5分前の状態まで戻せるようにする仕組み
    - 東京のリージョン全体が使えないときに備えて、大阪にバックアップを置く道
    - 証憑と、バックアップそのものを、管理者でも消せないように守る形

=== "文章を図に直す"

    次の文章を、図に直そう。太字が図形、「〜に」「〜から」が矢印です。

    1. 約400社の**利用者**は、東京の**会計のアプリ**を使う
    2. 仕訳は、東京の**RDS**（PostgreSQL）に置く。自動バックアップ（PITR）で、変更の記録を5分ごとに残し、35日保つ
    3. **AWS Backup**は、毎日RDSのバックアップを取り、**大阪のボールト**にコピーする。ボールトはロックし、管理者でも35日は消せない
    4. 証憑の画像とPDFは、東京の**S3**に置く。バージョン管理とObject Lockで、10年は書き換えも削除もできない
    5. S3は、証憑を**大阪のバケット**に複製する（15分以内）
    6. 東京が使えないときは、大阪のコピーから、IaCでDBとアプリを作り直す（8時間以内）。半年に1回、訓練する

### 確かめる

```bash
cd 1-workspace
python check.py CA01-DR-001-D1
```

チェックが見るのは、骨組み（だれが、何を通って、どこにつながるか）だけです。選んだ理由や、足りない部品は、Claudeに見てもらいます。

### Claudeにレビューしてもらう

```text
CA01-DR-001-D1
architecture.drawio をレビューしてください。hearing.md の要件に合わないところや、足りない部品を教えてください。答えは言わずに、ヒントからお願いします。
```

言われたことは、すぐに直さないで、要件のどれに関係するかを確かめてから直そう。

!!! mydiagram "これが、この章で作るアーキテクチャ"

    レビューで直した図が、この章で作るアーキテクチャです。このあとのレッスンでは、最初にこの図を開き、「今回作るのは図のどこか」を確かめてから進めます。

    このレッスンの残りを読み終えたら、もう一度図を見直そう。教材の図とちがうところは、どちらが要件に合うかを考えて、図を直してかまいません。

## まずイメージをつかもう

!!! analogy "例えると"

    バックアップは、**大事な書類のコピー**です。

    - 書き損じ（操作ミス）なら、机の引き出しのコピーで直せる
    - 事務所が火事（災害）なら、引き出しのコピーも燃える。別の建物に置いたコピーが要る
    - 泥棒（乗っ取り）は、見つけたコピーも捨てていく。鍵のかかった金庫に入れたコピーが要る

    **例えが合わないところ：** 紙のコピーは取った瞬間のものだけですが、データベースは、変更の記録（ログ）を残しておくと、記録のある範囲の好きな時刻に戻せます。

```mermaid
flowchart LR
  subgraph TK["東京（いつも使う）"]
    DB["仕訳の DB"] -->|"変更の記録<br>5分ごと"| PITR["自動バックアップ<br>（PITR）"]
    S3["証憑のバケット<br>Object Lock"]
  end
  subgraph OS["大阪（災害のとき）"]
    V["ロックしたボールト<br>（毎日のコピー）"]
    S3R["証憑の複製<br>Object Lock"]
  end
  DB -->|"AWS Backup<br>毎日"| V
  S3 -->|"複製"| S3R
```

## 仕組みを知ろう

### 1. RPOとRTO

| 言葉 | 意味 | いろは会計の操作ミスでは |
|---|---|---|
| RPO（目標復旧時点） | どこまでのデータを戻すか。失ってよい時間の長さ | 5分。消える直前の5分前まで戻す |
| RTO（目標復旧時間） | 起きてから何分で再開するか | 2時間 |

毎晩のダンプだけなら、最悪で約24時間分を失います。先月は、夜中の2時から夕方までの約9時間分を失いました。RPOを5分にするには、変更の記録（ログ）を残す仕組みが要ります。

### 2. 起きることで、使えるバックアップが違う

| 起きること | 使えるバックアップ | 使えないもの |
|---|---|---|
| 操作ミス | どれでも | ― |
| 東京のリージョン全体が使えない | 東京の外（大阪）にあるもの | 東京にしかないもの |
| 管理者を乗っ取られて消された | 管理者でも消せないもの | 同じアカウントで、ふつうに消せるもの |

RDSの自動バックアップは、変更の記録を5分ごとに保存します。保持の期間（最大35日）の中の好きな時刻に、新しいDBとして戻せます。操作ミスには、これがいちばん合います。ただし、東京にあり、管理者なら消せます。

### 3. 4つの作り方

リージョン全体が使えないときの作り方は、大きく4つあります（AWSのホワイトペーパーの分け方）。

| 作り方 | ふだん大阪で動いているもの | RPO | RTO | 費用の目安（月） |
|---|---|---|---|---|
| バックアップと復元 | バックアップのコピーだけ | 1日 | 数時間 | 約2,400円 |
| パイロットライト | DBのレプリカ（アプリは止めておく） | 数分 | 1〜2時間 | 約13,900円 |
| ウォームスタンバイ | 小さくした本番一式 | 数分 | 数十分 | 約25,000円 |
| マルチサイト（アクティブ・アクティブ） | 本番と同じもの | ほぼ0 | ほぼ0 | 約60,000円〜 |

費用は、DBの大きさ（db.t4g.medium、1時間$0.101）などから見積もった数字です。上に行くほど安く、下に行くほど早く戻せます。

伊呂波さんは、災害のときは「8時間以内・最大1日分のやり直し」でよいと決めました。それならバックアップと復元で足ります。要件を満たす中で、いちばん安いものを選びます。

### 4. 消せないバックアップ

| 仕組み | 何を守るか | 気をつけること |
|---|---|---|
| AWS Backupのボールトロック（ガバナンスモード） | ボールトの中の復旧ポイント | 権限のある人は、ロックを外せる |
| ボールトロック（コンプライアンスモード） | 同じ | 猶予の日数が過ぎると、だれも外せない。AWSにも外せない |
| S3 Object Lock（ガバナンス） | バケットの中のバージョン | `s3:BypassGovernanceRetention`を持つ人は消せる |
| S3 Object Lock（コンプライアンス） | 同じ | 保持の期限まで、ルートユーザーでも消せない。期限は延ばせるが、縮められない |

乗っ取りに備えるなら、本番ではコンプライアンスモードを使います。ただし、取り消せません。このコースの練習では、同じ日に消せるように、ガバナンスモードを使います。

### 5. バックアップと、保存（アーカイブ）は別のもの

帳簿と証憑は、税金の決まりで7年（赤字を繰り越した年は10年）残します。DBのバックアップを10年残すのは、戻すためには長すぎ、費用もかかります。

- バックアップ：戻すためのもの。35日ほど
- 保存：決まりのために残すもの。年度を締めたデータを書き出し、証憑と同じObject Lockのバケットに10年

### 6. 練習しないと、戻せるかわからない

手順書の分の合計がRTOに収まっていても、実際に戻せるかは、戻してみるまでわかりません。半年に1回、大阪で戻して時間を測ります（レッスン03）。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>RPO | 目標復旧時点。どこまでのデータを戻すか |
| <span class="term-star">★</span>RTO | 目標復旧時間。起きてから何分で再開するか |
| ☆PITR | ポイントインタイムリカバリ。変更の記録を使い、決めた時刻の状態に戻すこと |
| ☆パイロットライト | 別のリージョンで、DBなどの芯だけを動かしておく作り方 |
| ☆ボールトロック | AWS Backupのボールトの中の復旧ポイントを、決めた日数のあいだ消せなくする仕組み |
| ☆Object Lock | S3のバージョンを、決めた期間のあいだ上書きも削除もできなくする仕組み |

## 自分で書いてみよう　`CA01-DR-001-H1`

**作るファイル：** `aws/14-dr/01-requirements/dr.yml`

<!-- design:aws/14-dr/01-requirements/dr.yml -->
**`dr.yml`の設計**

1. `as_of`・`primary_region`（東京）・`dr_region`（大阪）と、`current.yml`と同じ`requirements`。
2. `strategy`：
    - `options`：4つの作り方。それぞれ`name`・`rpo_minutes`・`rto_minutes`・`cost_yen_per_month`・`note`
    - `choice`と`reason`：災害の要件を満たす中で、いちばん安いもの
3. `items`：`journal_db`と`receipts`。それぞれの`backups`に、`name`・`interval_minutes`・`retention_days`・`region`・`immutable`。
    - `journal_db`：PITR（5分）と、大阪のロックしたボールトへの毎日のコピー
    - `receipts`：`keep_years: 10`。Object Lockのバージョンと、大阪への複製
4. `runbooks`：`mistake`・`disaster`・`attack`の手順と分。合計がRTOを超えないように。
5. `drills`（半年以内の練習）・`cost_yen_per_month`（予算の中）・`not_doing`（しないことと理由を2つ以上）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DR-001-H1
```

## 計画を確かめるプログラム　`CA01-DR-001-H2`

**作るファイル：** `aws/14-dr/01-requirements/dr_plan.py`

<!-- design:aws/14-dr/01-requirements/dr_plan.py -->
**`dr_plan.py`の設計**

1. `qualifies(backup, scenario, primary_region)`：その場面で使えるか。
    - `disaster`：`region`が`primary_region`と違う
    - `attack`：`immutable`が真
    - それ以外：いつも使える
2. `worst_rpo(backups, scenario, primary_region)`：使えるものの`interval_minutes`の最小。なければ`None`。
3. `rto(steps)`：手順の`minutes`の合計。
4. `check(plan)`：問題を`(種類, 対象)`のリストで返す。
    - `RPO_MISS`（`項目/場面`）・`RETENTION_SHORT`（消せないものの保持が`keep_years`に足りない）
    - `NO_RUNBOOK`・`RTO_MISS`（場面）・`NO_DRILL`（`drill_every_days`より古い）・`OVER_BUDGET`
    - 日付は、YAMLの日付と文字列のどちらでも受け取る
5. `main(path)`：問題を1行ずつと件数を出す。問題があれば終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DR-001-H2
cd aws/14-dr/01-requirements
python dr_plan.py ../data/current.yml     # 11件
python dr_plan.py dr.yml                  # 0件
```

```text
RPO_MISS         journal_db/mistake
RPO_MISS         journal_db/disaster
RPO_MISS         journal_db/attack
RPO_MISS         receipts/mistake
...
NO_DRILL         drills
問題：11件
```

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 災害の`RPO_MISS`が消えない | 大阪にあるバックアップを入れたか。`region`の書き間違い |
| 乗っ取りの`RPO_MISS`が消えない | 管理者でも消せないもの（`immutable: true`）があるか |
| `TypeError`（日付の引き算） | YAMLの`2027-11-25`は日付になる。文字列のときも`date`にそろえる |
| パイロットライトを選びたくなる | RTO 8時間に、毎月11,000円を払う価値があるか |

!!! question "考えてみよう　`CA01-DR-001-Q1`"

    伊呂波さんが「やっぱり災害のときも、最大1時間分のやり直しにしたい」と言いました。

    - 4つの作り方のうち、どれなら満たせますか。月の費用はどう変わりますか。
    - 費用を増やさずに近づける方法はありますか。

!!! question "考えてみよう　`CA01-DR-001-Q2`"

    「バックアップは取っている。だから大丈夫」と言う人に、何を確かめてもらいますか。3つ挙げてください。

## Claudeと答え合わせしよう

```text
CA01-DR-001-H1
dr.yml を見て、乗っ取りのときの手順に抜けがないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - 起きることごとに、RPOとRTOを決める。それから作り方を選ぶ
    - 同じリージョンのバックアップは災害に、ふつうに消せるバックアップは乗っ取りに使えない
    - 要件を満たす中で、いちばん安い作り方を選ぶ
    - バックアップ（戻すため）と、保存（決まりのため）は分ける
    - 練習しないと、戻せるかわからない

!!! next "次のレッスン"

    次は、この設計のとおりにバックアップを作ります。大阪のロックしたボールトへのコピーと、消せない証憑のバケットを、実際に試します。
