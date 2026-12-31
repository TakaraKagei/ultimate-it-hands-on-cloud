---
id: CG01-COST-002
title: 無駄を見つけて減らす：使っていないリソース、止める予定、Cloud Storageのライフサイクル
level: クラウド
area: 費用の最適化
required: true
time_min: 150
cost: 約2円（10GBのディスク・静的IPアドレス・スナップショットを30分ほど）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Disk and image pricing"
    url: "https://cloud.google.com/compute/disks-image-pricing"
  - title: "VPC network pricing（外部IPアドレス）"
    url: "https://cloud.google.com/vpc/network-pricing"
  - title: "Object Lifecycle Management"
    url: "https://cloud.google.com/storage/docs/lifecycle"
  - title: "Cloud Storage pricing"
    url: "https://cloud.google.com/storage/pricing"
  - title: "Recommender：Idle resource recommendations"
    url: "https://cloud.google.com/compute/docs/viewing-and-applying-idle-resources-recommendations"
---

# 無駄を見つけて減らす：使っていないリソース、止める予定、Cloud Storageのライフサイクル

## このページでできるようになること

- 使っていないディスク・IPアドレス・スナップショット・VMを、プログラムで見つけられる
- 見つけたものを、大きさとこわさで並べ、消す・止める・変えるを決められる
- 本番を遅くせずに、費用を2割減らす計画を作れる
- Cloud Storageのライフサイクルで、あまり見ないデータを安いクラスへ移せる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/15-cost/02-waste/hearing.md` | 最初からある（打ち合わせのメモ） |
| `gcp/15-cost/data/inventory.json` | 最初からある（リソースの一覧。練習のデータ） |
| `gcp/15-cost/02-waste/savings.yml`・`lifecycle.json` | 自分で作る（`CG01-COST-002-H1`） |
| `gcp/15-cost/02-waste/waste.py` | 自分で作る（`CG01-COST-002-H2`） |

!!! mydiagram "今回作るアーキテクチャ"

    15章の最初のレッスンで描いた自分の構成図（`gcp/15-cost/01-billing/architecture.drawio`）を開いて、横に置こう。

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

    - だれもいない部屋の電気を消す（使っていないVM）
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
| つながっていないディスク | `users`がない、または空 | pd-standardは1GiBで月$0.052、pd-balancedは$0.13 |
| 予約したまま使っていない外部IPアドレス | `addressType`が`EXTERNAL`で、`status`が`RESERVED` | 1時間$0.015 |
| 元のディスクがないスナップショット | `sourceDisk`のディスクがもうない | 1GiBで月$0.064 |
| CPUがほとんど動いていないVM | 2週間の平均が5%より低い | 種類による |

単価は、Cloud BillingのカタログのAPIで確かめました。外部IPアドレスの料金のページの例は1時間$0.01です。東京のSKUは$0.015でした。単価は地域で違うので、使う地域のものを確かめます。

`gcloud compute disks list --format=json`は、空の`users`を出しません。`users`がないことも「つながっていない」と読みます。

スナップショットには、実際の保存量（`storageBytes`）があります。空のディスクから取ったスナップショットは、`diskSizeGb`が10でも、`storageBytes`は0でした。

### 2. 見つけたものの扱い

| 扱い | 合うもの | 気をつけること |
|---|---|---|
| 消す | 要らないと分かったもの | 戻せない。消す前にスナップショットを取るか、持ち主に確かめる |
| 止める予定 | 使う時間が決まっているもの | 起動に数分かかる。止まっている間も、ディスクとIPアドレスの料金はかかる |
| 約束の割引 | ずっと同じだけ使うもの | 確約利用割引。使い方が落ち着いてから。今回は案だけ |

Recommenderは、使っていないディスクやIPアドレスを教えてくれます。APIを有効にして（無料）試すと、作ったばかりのものには、まだ何も出ませんでした（`[]`）。しばらく使い方を見てから出る仕組みです。

### 3. Cloud Storageのライフサイクル

| クラス | 東京の1GiBの月額 | 最低の保存期間 |
|---|---|---|
| Standard | $0.023 | なし |
| Nearline | $0.016 | 30日 |
| Coldline | $0.006 | 90日 |
| Archive | $0.0025 | 365日 |

公式の説明から、次のことが分かります。

- ライフサイクルでクラスを変えるときは、早期削除の料金はかからない
- 移せるのは、冷たいほうへだけ（ColdlineからNearlineへは移らない）
- 決まりを変えてから効くまで、最大24時間かかる

Coldlineへ移す日を40日（Nearlineの10日あと）にした決まりも、受け付けられました。Cloud Storageは、日の間隔を確かめません。決まりが意味のあるものかは、自分で確かめます。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆ライフサイクル | 日数などで、オブジェクトのクラスを変えたり消したりする決まり |
| ☆ストレージクラス | 保存の料金と、取り出しの料金・最低の保存期間の組み合わせ |
| ☆適正化（ライトサイジング） | 使い方に合わせて、リソースの大きさを変えること |
| ☆確約利用割引 | 1年か3年使うと約束して、割り引いてもらう仕組み |

## 自分で書いてみよう　`CG01-COST-002-H1`

**作るファイル：** `gcp/15-cost/02-waste/savings.yml`と`lifecycle.json`

<!-- design:gcp/15-cost/02-waste/savings.yml -->
**`savings.yml`の設計**

1. `baseline_usd`（10月の請求。クレジットを引いたあと）・`target_percent`（20）・`target_usd`（baselineの2割）。
2. `actions`：見つけたもの・止める予定・ライフサイクル。それぞれ次を書く。
    - `id`・`kind`・`resource`・`env`・`monthly_usd`・`owner`・`risk`・`how`・`when`
    - 持ち主が分からないもの：`notify_days`（7以上）
    - 消すディスク：`backup_first: true`
3. 使っているGPUは`kind: schedule`。730時間から220時間に減らした分を`monthly_usd`にする。
4. `total_monthly_usd`（actionsの合計）・`not_now`（本番を小さくする・確約利用割引）・`keep_it_small`。
<!-- /design -->

<!-- design:gcp/15-cost/02-waste/lifecycle.json -->
**`lifecycle.json`の設計**

1. `logs/`の下のStandardを30日でNearline、Nearlineを90日でColdlineへ（`matchesStorageClass`でいまのクラスを決める）。
2. 400日で消す。
3. 途中で止まったアップロード（マルチパート）を7日で片付ける。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-COST-002-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`waste.py`に、使われずにお金だけかかっているもの（つながっていないディスク・使っていないIPアドレスなど）を探すプログラムを書きます。

- `unattached_disks`・`idle_addresses`などの関数：むだの種類ごとに探し、1か月の金額を出す
- 動かし方：`--inventory`で一覧のファイルから、`--project`で自分のプロジェクトから読む

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | どちらか1つだけ：add_mutually_exclusive_group | `--inventory`と`--project`を、どちらか1つだけ受け取る |

`waste.py`を書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### どちらか1つだけ：add_mutually_exclusive_group

**目的：** `waste.py`は、練習用の一覧から読むか、自分のプロジェクトから読むかの、どちらか1つで動きます。両方を渡したり、どちらも渡さなかったりしたら、止めます。

`--inventory ファイル`（一覧から読む）と`--project ID`（自分のプロジェクトから読む）は、どちらか1つだけを渡します。`ap.add_mutually_exclusive_group(required=True)`でグループを作り、その中に`add_argument`します。両方を渡したときと、どちらも渡さないときは、エラーで止まります。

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
>>> g.add_argument("--project")
_StoreAction(option_strings=['--project'], dest='project', nargs=None, const=None, default=None, type=None, choices=None, required=False, help=None, metavar=None, deprecated=False)
>>> a = ap.parse_args(["--inventory", "inventory.json"])
>>> a.inventory, a.project
('inventory.json', None)
>>> try:
...     ap.parse_args(["--inventory", "x.json", "--project", "my-project"])
... except argparse.ArgumentError as e:
...     print(e)
...
argument --project: not allowed with argument --inventory
```

`exit_on_error=False`は、エラーでも対話モードごと終わらないようにする、試すための指定です（`waste.py`には書きません）。

`gcloud_json`の`*args`は、受け取った引数をまとめたタプルです。`["gcloud", *args, "--format=json"]`のようにリストの中で`*`を付けると、その中身を広げて並べます。

```pycon
>>> def cmd(*args):
...     return ["gcloud", *args, "--format=json"]
...
>>> cmd("compute", "disks", "list")
['gcloud', 'compute', 'disks', 'list', '--format=json']
```

試し終わったら、`exit()`で対話モードを終わります。

## 無駄を見つけるプログラム　`CG01-COST-002-H2`

**作るファイル：** `gcp/15-cost/02-waste/waste.py`

<!-- design:gcp/15-cost/02-waste/waste.py -->
**`waste.py`の設計**

1. 見つけたものは、どれも`kind`・`id`・`monthly_usd`・`action`の辞書にする。
2. `unattached_disks(disks, prices)`：`users`がない・空のもの。大きさ×種類の単価（種類は`type`のURLの最後）。
3. `idle_addresses(addresses, prices)`：外部で`RESERVED`のもの。1時間の単価×730。
4. `orphan_snapshots(snapshots, disks, today, min_days, prices)`：元のディスクがなく、`min_days`日より古いもの。費用は`storageBytes`から。
5. `idle_instances(instances, threshold, prices)`：本番でなく、CPUの平均が`threshold`%より低いもの。
6. `find_all(inv)`：全部をまとめ、大きい順に並べる。
7. `--project`のときは、ラベル`project=uitho-cloud`のものだけを`gcloud`で読む（読むだけで、変えない）。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-COST-002-H2
cd gcp/15-cost/02-waste
python waste.py --inventory ../data/inventory.json
```

一覧からは7件、月に約874ドル分が見つかりました。いちばん大きいのは、使っていないGPU（約734ドル）です。使っているGPUを止める予定（約513ドル）と合わせると、目標の2割を大きく超えます。

## 使って確かめよう：自分のプロジェクトで見つける

わざと「使っていないもの」を作り、`waste.py`で見つけます。

```bash
Z=asia-northeast1-a; L=project=uitho-cloud,lesson=15-cost
gcloud compute disks create uitho-pocket-old-disk --zone $Z --size 10GB --type pd-standard --labels $L
gcloud compute disks create uitho-pocket-gone-disk --zone $Z --size 10GB --type pd-standard --labels $L
gcloud compute snapshots create uitho-pocket-old-snap --source-disk uitho-pocket-gone-disk \
  --source-disk-zone $Z --storage-location asia-northeast1 --labels $L
gcloud compute disks delete uitho-pocket-gone-disk --zone $Z      # 元のディスクを消す
gcloud compute addresses create uitho-pocket-unused-ip --region asia-northeast1
gcloud compute addresses update uitho-pocket-unused-ip --region asia-northeast1 --update-labels $L
python waste.py --project $(gcloud config get-value project) --min-days 0
```

```text
idle_address     uitho-pocket-unused-ip  10.95
unattached_disk  uitho-pocket-old-disk    0.52
orphan_snapshot  uitho-pocket-old-snap    0.0
```

作った3つが、全部見つかりました。スナップショットは空のディスクから取ったので、0ドルです。

続けて、ライフサイクルを試します。

```bash
B=uitho-pocket-logs-$(python -c "import secrets;print(secrets.token_hex(3))")
gcloud storage buckets create gs://$B --location asia-northeast1 \
  --uniform-bucket-level-access --public-access-prevention
gcloud storage buckets update gs://$B --update-labels project=uitho-cloud
gcloud storage buckets update gs://$B --lifecycle-file lifecycle.json
gcloud storage buckets describe gs://$B --format="json(lifecycle_config)"
```

`describe`で、書いた4つの決まりが入っていることを確かめました。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| 消したあと「必要だった」と言われた | 消す前にスナップショットを取ったか。持ち主に1週間知らせたか |
| 止める予定にしたのに費用が減らない | ディスクとIPアドレスの料金は、止めてもかかる |
| `users`で`KeyError` | `gcloud`は空の`users`を出さない。`d.get("users")`で読む |
| Recommenderに何も出ない | 使い方を見るのに日数がかかる。作ってすぐは出ない |

!!! question "考えてみよう　`CG01-COST-002-Q1`"

    計画どおりにすると、10月より6割以上減ります。田中さんは「それなら目標を5割にしよう」と言いました。賛成しますか。理由も考えてください。

!!! question "考えてみよう　`CG01-COST-002-Q2`"

    2か月後、GPUの使い方が落ち着きました。確約利用割引を買うかどうかを、どう決めますか。何のデータを見ますか。

## Claudeと答え合わせしよう

```text
CG01-COST-002-H1
savings.yml を見て、田中さんに説明する順番を、一緒に考えてください。
```

!!! essential "ここが大事"

    - 使っていないのにお金がかかるもの（ディスク・IPアドレス・スナップショット）を、定期的に探す
    - 大きくて、こわくないものから減らす。本番には触らない
    - 消す前に、バックアップを取るか、持ち主に知らせる
    - 使っているものは、使う時間だけ動かす
    - ライフサイクルは冷たいほうへだけ移る。日の間隔は自分で確かめる

## 片付け

```bash
gcloud compute disks delete uitho-pocket-old-disk --zone asia-northeast1-a
gcloud compute snapshots delete uitho-pocket-old-snap
gcloud compute addresses delete uitho-pocket-unused-ip --region asia-northeast1
gcloud storage rm -r gs://$B
gcloud compute disks list --filter="labels.project=uitho-cloud"     # 何も出ない
```

これで15章は終わりです。

!!! next "次の章"

    次は、まとめの章です。提案依頼書（RFP）を読み、要件を決め、作り、引き渡すまでを、1つの案件として通します。
