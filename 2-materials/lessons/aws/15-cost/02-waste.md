---
id: CA01-COST-002
title: 無駄を見つけて減らす：使っていないリソース、止める予定、S3のライフサイクル
level: クラウド
area: 費用の最適化
required: true
time_min: 150
cost: 約1円（1GBのボリューム・Elastic IP・スナップショットを30分ほど）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Amazon EBS pricing"
    url: "https://aws.amazon.com/ebs/pricing/"
  - title: "Amazon VPC pricing（Public IPv4 address）"
    url: "https://aws.amazon.com/vpc/pricing/"
  - title: "Transitioning objects using Amazon S3 Lifecycle"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/lifecycle-transition-general-considerations.html"
  - title: "Amazon S3 pricing"
    url: "https://aws.amazon.com/s3/pricing/"
  - title: "AWS Compute Optimizer"
    url: "https://docs.aws.amazon.com/compute-optimizer/latest/ug/what-is-compute-optimizer.html"
---

# 無駄を見つけて減らす：使っていないリソース、止める予定、S3のライフサイクル

## このページでできるようになること

- 使っていないボリューム・IPアドレス・スナップショット・サーバーを、プログラムで見つけられる
- 見つけたものを、大きさとこわさで並べ、消す・止める・変えるを決められる
- 本番を遅くせずに、費用を2割減らす計画を作れる
- S3のライフサイクルで、あまり見ないデータを安いクラスへ移せる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/15-cost/02-waste/hearing.md` | 最初からある（打ち合わせのメモ） |
| `aws/15-cost/data/inventory.json` | 最初からある（リソースの一覧。練習のデータ） |
| `aws/15-cost/02-waste/savings.yml`・`lifecycle.json` | 自分で作る（`CA01-COST-002-H1`） |
| `aws/15-cost/02-waste/waste.py` | 自分で作る（`CA01-COST-002-H2`） |

!!! mydiagram "今回作るアーキテクチャ"

    15章の最初のレッスンで描いた自分の構成図（`aws/15-cost/01-billing/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図のレポートで見つけた無駄（使っていないリソース・止めてよい時間・古いデータ）を減らします
    - 減らしたものと、月にいくら減るかを、図のリソースの横に書きこもう

## 案件の場面

!!! case "消してよいものと、消してはいけないもの"

    **CTO 田中さん：** 01のレポートで、GPUが大きいのは分かりました。全部止めればいいんですか。
    **機械学習 木村さん：** 1台はもう使っていません。でも、もう1台は毎日の学習に使っています。
    **先輩 真壁さん：** 使っていないものは消し、使っているものは使う時間だけ動かそう。本番には触らない。持ち主の分からないものは、知らせてから消す。

`hearing.md`を読んでから進みます。

## まずイメージをつかもう

!!! analogy "例えると"

    費用を減らすのは、**家の電気代を減らす**のに似ています。

    - だれもいない部屋の電気を消す（使っていないサーバー）
    - 使わない家電のコンセントを抜く（つながっていないディスクやIPアドレス）
    - 夜だけ動かす家電は、タイマーにする（止める予定）
    - 古い服は、押し入れの奥にしまう（安い保存のクラス）

    **例えが合わないところ：** 家電は抜いてもまた使えますが、消したディスクやIPアドレスは戻りません。

```mermaid
flowchart LR
  INV["一覧<br>inventory.json"] --> W["waste.py<br>見つける"]
  W --> PLAN["savings.yml<br>大きさとこわさで並べる"]
  PLAN --> A1["消す<br>（バックアップか、知らせてから）"]
  PLAN --> A2["止める予定"]
  PLAN --> A3["安いクラスへ<br>lifecycle.json"]
```

## 仕組みを知ろう

### 1. 使っていないのに、お金がかかるもの

| もの | 見分け方 | 東京の単価（2026年12月） |
|---|---|---|
| つながっていないボリューム | `State`が`available` | gp2は1GBで月$0.12、gp3は$0.096 |
| つながっていないElastic IP | `AssociationId`がない | 1時間$0.005 |
| 元のボリュームがないスナップショット | `VolumeId`のボリュームがもうない | 1GBで月$0.05 |
| CPUがほとんど動いていないサーバー | 2週間の平均が5%より低い | 種類による |

単価は、AWSの価格表（Price List API）で確かめました。スナップショットは、前のものとの差分だけを保存します。`VolumeSize`で計算した額は、上限の見積もりです。

### 2. 見つけたものの扱い

| 扱い | 合うもの | 気をつけること |
|---|---|---|
| 消す | 要らないと分かったもの | 戻せない。消す前にスナップショットを取るか、持ち主に確かめる |
| 止める予定 | 使う時間が決まっているもの | 起動に数分かかる。止まっている間も、ディスクの料金はかかる |
| 変える | gp2のボリューム | gp3へは止めずに変えられる。性能（IOPS・スループット）を確かめる |
| 約束の割引 | ずっと同じだけ使うもの | 使い方が落ち着いてから。今回は案だけ |

AWS Compute Optimizerを使うと、サーバーの大きさの提案も受けられます。有効にするのはアカウントの設定なので、このレッスンでは使いません。

### 3. S3のライフサイクル

日がたつと見なくなるデータは、安いクラスへ移します。

| クラス | 東京の1GBの月額 | 向いているもの |
|---|---|---|
| Standard | $0.025 | よく見るもの |
| Standard-IA | $0.0138 | たまに見るもの。取り出しに料金がかかる |
| Glacier Instant Retrieval | $0.005 | ほとんど見ないが、すぐ取り出したいもの |

実際に試すと、次のことが分かりました。

- Standard-IAへ10日で移す決まりも、受け付けられた
- Standard-IAから次のクラスへは、30日以上あける必要がある。20日あとにすると断られた

```text
'Days' in the 'Transition' action for StorageClass 'GLACIER_IR' ... must be 30 days more than ... 'STANDARD_IA'
```

- 決まりを読み返すと、`TransitionDefaultMinimumObjectSize: all_storage_classes_128K`が付いていた。128KBより小さいオブジェクトは移さない

小さいログをたくさん置くと、移らずにStandardのまま残ります。ログはまとめて大きなファイルにしてから置くと、移せるようになります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆ライフサイクル | 日数などで、オブジェクトのクラスを変えたり消したりする決まり |
| ☆ストレージクラス | 保存の料金と、取り出しの料金・速さの組み合わせ |
| ☆適正化（ライトサイジング） | 使い方に合わせて、リソースの大きさを変えること |
| ☆Savings Plans | 1時間あたりの使う額を1年か3年約束して、割り引いてもらう仕組み |

## 自分で書いてみよう　`CA01-COST-002-H1`

**作るファイル：** `aws/15-cost/02-waste/savings.yml`と`lifecycle.json`

<!-- design:aws/15-cost/02-waste/savings.yml -->
**`savings.yml`の設計**

1. `baseline_usd`（10月の請求）・`target_percent`（20）・`target_usd`（baselineの2割）。
2. `actions`：見つけたもの・止める予定・ライフサイクル。それぞれ次を書く。
    - `id`・`kind`・`resource`・`env`・`monthly_usd`・`owner`・`risk`・`how`・`when`
    - 持ち主が分からないもの：`notify_days`（7以上）
    - 消すボリューム：`backup_first: true`
3. 使っているGPUは`kind: schedule`。730時間から220時間に減らした分を`monthly_usd`にする。
4. `total_monthly_usd`（actionsの合計）・`not_now`（本番を小さくする・Savings Plans）・`keep_it_small`。
<!-- /design -->

<!-- design:aws/15-cost/02-waste/lifecycle.json -->
**`lifecycle.json`の設計**

1. `logs/`の下に、30日でStandard-IA、90日でGlacier Instant Retrieval。
2. 400日で消す。
3. 途中で止まったアップロード（マルチパート）を7日で片付ける。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-COST-002-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`waste.py`に、使われずにお金だけかかっているもの（つながっていないディスク・使っていないIPアドレスなど）を探すプログラムを書きます。

- `unattached_volumes`・`idle_addresses`・`orphan_snapshots`・`gp2_to_gp3`・`idle_instances`：むだの種類ごとに探し、1か月の金額を出す
- `find_all`：全部をまとめて、金額の大きい順に並べる
- 動かし方：`--inventory`で一覧のファイルから、`--region`で自分のアカウントから読む

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | どちらか1つだけ：add_mutually_exclusive_group | `--inventory`と`--region`を、どちらか1つだけ受け取る |
| 2 | タグで絞って読む | `--region`で、`project=uitho-cloud`のタグのものだけを読む |

`waste.py`を書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. どちらか1つだけ：add_mutually_exclusive_group

**目的：** `waste.py`は、練習用の一覧から読むか、自分のアカウントから読むかの、どちらか1つで動きます。両方を渡したり、どちらも渡さなかったりしたら、止めます。

`--inventory ファイル`（一覧から読む）と`--region 名前`（自分のアカウントから読む）は、どちらか1つだけを渡します。`ap.add_mutually_exclusive_group(required=True)`でグループを作り、その中に`add_argument`します。両方を渡したときと、どちらも渡さないときは、エラーで止まります。

```python title="一般形"
グループ = 引数の解析.add_mutually_exclusive_group(required=True)   # どれか1つだけを渡す引数のまとまり
グループ.add_argument("--名前")
```

```pycon
>>> import argparse
>>> ap = argparse.ArgumentParser(prog="waste.py", exit_on_error=False)
>>> g = ap.add_mutually_exclusive_group(required=True)
>>> g.add_argument("--inventory")
_StoreAction(option_strings=['--inventory'], dest='inventory', nargs=None, const=None, default=None, type=None, choices=None, required=False, help=None, metavar=None, deprecated=False)
>>> g.add_argument("--region")
_StoreAction(option_strings=['--region'], dest='region', nargs=None, const=None, default=None, type=None, choices=None, required=False, help=None, metavar=None, deprecated=False)
>>> a = ap.parse_args(["--inventory", "inventory.json"])
>>> a.inventory, a.region
('inventory.json', None)
>>> try:
...     ap.parse_args(["--inventory", "x.json", "--region", "ap-northeast-1"])
... except argparse.ArgumentError as e:
...     print(e)
...
argument --region: not allowed with argument --inventory
```

`exit_on_error=False`は、エラーでも対話モードごと終わらないようにする、試すための指定です（`waste.py`には書きません）。

### 2. タグで絞って読む

**目的：** 自分のアカウントには、この講座と関係のないものもあります。`--region`では、この講座で作ったものだけを読みます。

EC2の`describe_…`は、`Filters=[{"Name": "tag:キー", "Values": [値]}]`で、タグの合うものだけを返します。

| 呼び出し | 返ってくるもの |
|---|---|
| `ec2.describe_volumes(Filters=…)` | `["Volumes"]`：1つずつ`"VolumeId"`・`"State"`（`available`はつながっていない）・`"Size"`・`"VolumeType"` |
| `ec2.describe_snapshots(OwnerIds=["self"], Filters=…)` | `["Snapshots"]`：自分のスナップショット。`"VolumeId"`（元のボリューム）・`"StartTime"` |
| `ec2.describe_addresses(Filters=…)` | `["Addresses"]`：Elastic IP。つながっていなければ`"AssociationId"`がない |

どれも、読むだけで、何も変えません。

試し終わったら、`exit()`で対話モードを終わります。

## 無駄を見つけるプログラム　`CA01-COST-002-H2`

**作るファイル：** `aws/15-cost/02-waste/waste.py`

<!-- design:aws/15-cost/02-waste/waste.py -->
**`waste.py`の設計**

1. 見つけたものは、どれも`kind`・`id`・`monthly_usd`・`action`の辞書にする。
2. `unattached_volumes(volumes, prices)`：`State`が`available`のもの。大きさ×種類の単価。
3. `idle_addresses(addresses, prices)`：`AssociationId`がないもの。1時間の単価×730。
4. `orphan_snapshots(snapshots, volumes, today, min_days, prices)`：元のボリュームがなく、`min_days`日より古いもの。
5. `gp2_to_gp3(volumes, prices)`：使っているgp2。大きさ×単価の差。
6. `idle_instances(instances, threshold, prices)`：本番でなく、CPUの平均が`threshold`%より低いもの。
7. `find_all(inv)`：全部をまとめ、大きい順に並べる。
8. `--region`のときは、`project=uitho-cloud`のタグのものだけを読む（読むだけで、変えない）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-COST-002-H2
cd aws/15-cost/02-waste
python waste.py --inventory ../data/inventory.json
```

一覧からは8件、月に約866ドル分が見つかりました。いちばん大きいのは、使っていないGPU（約734ドル）です。使っているGPUを止める予定（約513ドル）と合わせると、目標の2割を大きく超えます。

## 使って確かめよう：自分のアカウントで見つける

わざと「使っていないもの」を作り、`waste.py`で見つけます。

```bash
R=ap-northeast-1
TAGS='Tags=[{Key=project,Value=uitho-cloud},{Key=lesson,Value=15-cost}]'
V1=$(aws ec2 create-volume --availability-zone ${R}a --size 1 --volume-type gp2 \
  --tag-specifications "ResourceType=volume,$TAGS" --query VolumeId --output text)
V2=$(aws ec2 create-volume --availability-zone ${R}a --size 1 --volume-type gp2 \
  --tag-specifications "ResourceType=volume,$TAGS" --query VolumeId --output text)
EIP=$(aws ec2 allocate-address --domain vpc \
  --tag-specifications "ResourceType=elastic-ip,$TAGS" --query AllocationId --output text)
aws ec2 wait volume-available --volume-ids $V2
SN=$(aws ec2 create-snapshot --volume-id $V2 \
  --tag-specifications "ResourceType=snapshot,$TAGS" --query SnapshotId --output text)
aws ec2 wait snapshot-completed --snapshot-ids $SN
aws ec2 delete-volume --volume-id $V2          # 元のボリュームを消す
python waste.py --region $R --min-days 0       # 作ったばかりなので、日数の条件を外す
```

```text
idle_address       eipalloc-…  3.65
unattached_volume  vol-…       0.12
orphan_snapshot    snap-…      0.05
```

作った3つが、全部見つかりました。

続けて、ライフサイクルを試します。

```bash
B=uitho-pocket-logs-$(python -c "import secrets;print(secrets.token_hex(3))")
aws s3api create-bucket --bucket $B --region $R --create-bucket-configuration LocationConstraint=$R
aws s3api put-bucket-lifecycle-configuration --bucket $B --lifecycle-configuration file://lifecycle.json
echo "log line" | aws s3 cp - s3://$B/logs/2027-11-20.log
aws s3api head-object --bucket $B --key logs/2027-11-20.log --query Expiration
```

```text
"expiry-date=\"Sat, 29 Jan 2028 00:00:00 GMT\", rule-id=\"logs-archive-400days\""
```

置いたオブジェクトに、いつ消えるかが付いていました（2026年12月25日に置いたもの）。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 消したあと「必要だった」と言われた | 消す前にスナップショットを取ったか。持ち主に1週間知らせたか |
| 止める予定にしたのに費用が減らない | ディスクとIPアドレスの料金は、止めてもかかる |
| ライフサイクルで移らない | 128KBより小さいオブジェクトは、既定では移らない |
| `InvalidArgument`（Transition） | Standard-IAから次のクラスまで、30日以上あけたか |

!!! question "考えてみよう　`CA01-COST-002-Q1`"

    計画どおりにすると、10月より6割以上減ります。田中さんは「それなら目標を5割にしよう」と言いました。賛成しますか。理由も考えてください。

!!! question "考えてみよう　`CA01-COST-002-Q2`"

    2か月後、GPUの使い方が落ち着きました。Savings Plansを買うかどうかを、どう決めますか。何のデータを見ますか。

## Claudeと答え合わせしよう

```text
CA01-COST-002-H1
savings.yml を見て、田中さんに説明する順番を、一緒に考えてください。
```

!!! essential "ここが大事"

    - 使っていないのにお金がかかるもの（ディスク・IPアドレス・スナップショット）を、定期的に探す
    - 大きくて、こわくないものから減らす。本番には触らない
    - 消す前に、バックアップを取るか、持ち主に知らせる
    - 使っているものは、使う時間だけ動かす
    - ライフサイクルの決まりは、試して確かめる（30日の間隔・128KB）

## 片付け

```bash
aws ec2 delete-volume --volume-id $V1
aws ec2 release-address --allocation-id $EIP
aws ec2 delete-snapshot --snapshot-id $SN
aws s3 rb s3://$B --force
aws ec2 describe-volumes --filters Name=tag:project,Values=uitho-cloud --query 'length(Volumes)'   # 0
```

これで15章は終わりです。

!!! next "次の章"

    次は、まとめの章です。提案依頼書（RFP）を読み、要件を決め、作り、引き渡すまでを、1つの案件として通します。
