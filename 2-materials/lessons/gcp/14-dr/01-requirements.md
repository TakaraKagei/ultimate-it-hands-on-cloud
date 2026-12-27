---
id: CG01-DR-001
title: 災害対策の設計：RPO・RTOと、4つの作り方
level: クラウド
area: 災害対策
required: true
time_min: 120
cost: 無料（手元で設計とプログラムを書く）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Disaster recovery planning guide（Google Cloud）"
    url: "https://cloud.google.com/architecture/dr-scenarios-planning-guide"
  - title: "Cloud SQL backup options（保持の日数・置き場所）"
    url: "https://cloud.google.com/sql/docs/postgres/backup-recovery/backup-options"
  - title: "Cloud SQL point-in-time recovery"
    url: "https://cloud.google.com/sql/docs/postgres/backup-recovery/pitr"
  - title: "Cloud Storage Bucket Lock（保持ポリシー）"
    url: "https://cloud.google.com/storage/docs/bucket-lock"
  - title: "Cloud Storage availability and durability（デュアルリージョンの複製）"
    url: "https://cloud.google.com/storage/docs/availability-durability"
  - title: "国税庁 No.5930 帳簿書類等の保存期間"
    url: "https://www.nta.go.jp/taxes/shiraberu/taxanswer/hojin/5930.htm"
---

# 災害対策の設計：RPO・RTOと、4つの作り方

## このページでできるようになること

- 起きることごとに、RPO（どこまで戻すか）とRTO（何分で再開するか）を決められる
- 4つの作り方を、RPO・RTO・費用で比べて選べる
- 操作ミス・災害・乗っ取りのそれぞれで、どのバックアップが使えるかを説明できる
- 計画の誤りを、プログラムで見つけられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/14-dr/01-requirements/hearing.md` | 最初からある（ヒアリングのメモ） |
| `gcp/14-dr/data/current.yml` | 最初からある（中津さんが書いた、いまの計画） |
| `gcp/14-dr/01-requirements/dr.yml` | 自分で作る（`CG01-DR-001-H1`） |
| `gcp/14-dr/01-requirements/dr_plan.py` | 自分で作る（`CG01-DR-001-H2`） |

## 案件の場面

!!! case "9時間分の入力が消えました"

    **代表 伊呂波さん：** 先月、1社分の仕訳が消えました。毎晩のバックアップから戻したら、その日の入力が全部なくなって、お客さまに入れ直してもらいました。
    **開発リーダー 中津さん：** 戻すのに4時間かかって、その間、全社が使えませんでした。
    **先輩 真壁さん：** 「バックアップがある」だけでは足りないんだ。何が起きたら、どこまで、何分で戻すかを決めてから、作り方を選ぼう。

`hearing.md`を読んでから進みます。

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
    DB["仕訳の DB<br>（PITR のログ）"]
  end
  subgraph OS["大阪（災害のとき）"]
    BK["自動バックアップ<br>（置き場所を大阪に）"]
    EX["書き出しのバケット<br>保持ポリシー"]
  end
  subgraph DR["東京と大阪のデュアルリージョン"]
    GCS["証憑のバケット<br>保持ポリシー（ロック）"]
  end
  DB -->|"毎日"| BK
  DB -->|"毎日の書き出し"| EX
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

Cloud SQLのポイントインタイムリカバリ（PITR）は、変更の記録（ログ）を残します。Enterpriseエディションでは最大7日のあいだの好きな時刻に、クローン（新しいインスタンス）として戻せます。操作ミスには、これがいちばん合います。

自動バックアップは1日1回です。置き場所を決めないと、近くのマルチリージョンに置かれます。大阪（`asia-northeast2`）を指定すると、東京が使えなくても戻せます。ただし、プロジェクトの管理者なら消せます。

### 3. 4つの作り方

リージョン全体が使えないときの作り方は、大きく4つに分けられます。

| 作り方 | ふだん大阪で動いているもの | RPO | RTO | 費用の目安（月） |
|---|---|---|---|---|
| バックアップと復元 | バックアップと書き出しだけ | 1日 | 数時間 | 約2,800円 |
| パイロットライト | リージョンをまたぐDBのレプリカ（アプリは止めておく） | 数分 | 1〜2時間 | 約19,200円 |
| ウォームスタンバイ | 小さくした本番一式 | 数分 | 数十分 | 約30,000円 |
| マルチサイト（アクティブ・アクティブ） | 本番と同じもの | ほぼ0 | ほぼ0 | 約70,000円〜 |

費用は、DBの大きさ（2 vCPU・4GB。vCPUが1時間$0.0537、メモリが1GBで1時間$0.0091）などから見積もった数字です。パイロットライトは、予算の15,000円を超えます。上に行くほど安く、下に行くほど早く戻せます。

伊呂波さんは、災害のときは「8時間以内・最大1日分のやり直し」でよいと決めました。それならバックアップと復元で足ります。要件を満たす中で、いちばん安いものを選びます。

### 4. 消せないバックアップ

| 仕組み | 何を守るか | 気をつけること |
|---|---|---|
| Cloud SQLのバックアップ | DBの復旧 | プロジェクトの管理者なら消せる |
| 保持ポリシー（ロックしない） | バケットの中のオブジェクト | 期間のあいだ上書きも削除もできない。ただし、ポリシーそのものは縮めたり外したりできる |
| 保持ポリシー（ロックする） | 同じ | 外すことも縮めることもできない。ロックは取り消せない。すべてのオブジェクトの期間が過ぎるまで、バケットも消せない |

乗っ取りに備えるなら、DBを毎日書き出し、保持ポリシーをロックした大阪のバケットに置きます。Cloud SQLには、書く権限（`roles/storage.objectCreator`）だけを与えます。このコースの練習では、同じ日に消せるように、ロックしません。

Cloud SQLには、Backup and DRのボールトにバックアップを置く「拡張バックアップ」もあります。このコースでは使いません。

### 5. バックアップと、保存（アーカイブ）は別のもの

帳簿と証憑は、税金の決まりで7年（赤字を繰り越した年は10年）残します。DBのバックアップを10年残すのは、戻すためには長すぎ、費用もかかります。

- バックアップ：戻すためのもの。35日ほど
- 保存：決まりのために残すもの。年度を締めたデータを書き出し、証憑と同じロックしたバケットに10年

### 6. 練習しないと、戻せるかわからない

手順書の分の合計がRTOに収まっていても、実際に戻せるかは、戻してみるまでわかりません。半年に1回、大阪で戻して時間を測ります（レッスン03）。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| <span class="term-star">★</span>RPO | 目標復旧時点。どこまでのデータを戻すか |
| <span class="term-star">★</span>RTO | 目標復旧時間。起きてから何分で再開するか |
| ☆PITR | ポイントインタイムリカバリ。変更の記録を使い、決めた時刻の状態に戻すこと |
| ☆パイロットライト | 別のリージョンで、DBなどの芯だけを動かしておく作り方 |
| ☆保持ポリシー | Cloud Storageのバケットのオブジェクトを、決めた期間のあいだ上書きも削除もできなくする仕組み |
| ☆デュアルリージョン | 2つのリージョンにデータを置く、Cloud Storageのバケットの場所 |

## 自分で書いてみよう　`CG01-DR-001-H1`

**作るファイル：** `gcp/14-dr/01-requirements/dr.yml`

<!-- design:gcp/14-dr/01-requirements/dr.yml -->
**`dr.yml`の設計**

1. `as_of`・`primary_region`（東京）・`dr_region`（大阪）と、`current.yml`と同じ`requirements`。
2. `strategy`：
    - `options`：4つの作り方。それぞれ`name`・`rpo_minutes`・`rto_minutes`・`cost_yen_per_month`・`note`
    - `choice`と`reason`：災害の要件を満たす中で、いちばん安いもの
3. `items`：`journal_db`と`receipts`。それぞれの`backups`に、`name`・`interval_minutes`・`retention_days`・`region`・`immutable`。
    - `journal_db`：PITR（5分）、大阪に置く毎日の自動バックアップ、大阪の保持ポリシーのバケットへの毎日の書き出し
    - `receipts`：`keep_years: 10`。保持ポリシーをロックしたバケットと、東京と大阪のデュアルリージョン（既定の複製は、100%を12時間以内）
4. `runbooks`：`mistake`・`disaster`・`attack`の手順と分。合計がRTOを超えないように。
5. `drills`（半年以内の練習）・`cost_yen_per_month`（予算の中）・`not_doing`（しないことと理由を2つ以上）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DR-001-H1
```

## 計画を確かめるプログラム　`CG01-DR-001-H2`

**作るファイル：** `gcp/14-dr/01-requirements/dr_plan.py`

<!-- design:gcp/14-dr/01-requirements/dr_plan.py -->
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
python check.py CG01-DR-001-H2
cd gcp/14-dr/01-requirements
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
| 乗っ取りの`RPO_MISS`が消えない | 管理者でも消せないもの（`immutable: true`）があるか。Cloud SQLのバックアップは消せる |
| `TypeError`（日付の引き算） | YAMLの`2027-11-25`は日付になる。文字列のときも`date`にそろえる |
| パイロットライトを選びたくなる | 予算を超える。RTO 8時間に、毎月16,000円を払う価値があるか |

!!! question "考えてみよう　`CG01-DR-001-Q1`"

    伊呂波さんが「やっぱり災害のときも、最大1時間分のやり直しにしたい」と言いました。

    - 4つの作り方のうち、どれなら満たせますか。月の費用はどう変わりますか。
    - 費用を増やさずに近づける方法はありますか。

!!! question "考えてみよう　`CG01-DR-001-Q2`"

    「バックアップは取っている。だから大丈夫」と言う人に、何を確かめてもらいますか。3つ挙げてください。

## Claudeと答え合わせしよう

```text
CG01-DR-001-H1
dr.yml を見て、乗っ取りのときの手順に抜けがないか、一緒に確かめてください。
```

!!! essential "ここが大事"

    - 起きることごとに、RPOとRTOを決める。それから作り方を選ぶ
    - 同じリージョンのバックアップは災害に、ふつうに消せるバックアップは乗っ取りに使えない
    - 要件を満たす中で、いちばん安い作り方を選ぶ
    - バックアップ（戻すため）と、保存（決まりのため）は分ける
    - 練習しないと、戻せるかわからない

!!! next "次のレッスン"

    次は、この設計のとおりにバックアップを作ります。大阪に置くバックアップと書き出し、消せない証憑のバケットを、実際に試します。
