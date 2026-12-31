---
id: CA01-DR-003
title: 災害対策の訓練：大阪でDBを戻し、RTOを測る
level: クラウド
area: 災害対策
required: true
time_min: 150
cost: 約5円（大阪で DB を30分ほど。ネットワークの部分は無料）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "AWS Backup：Restore an Amazon RDS database"
    url: "https://docs.aws.amazon.com/aws-backup/latest/devguide/restoring-rds.html"
  - title: "Password management with Amazon RDS and AWS Secrets Manager"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html"
  - title: "Disaster recovery options in the cloud（AWS のホワイトペーパー）"
    url: "https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-options-in-the-cloud.html"
---

# 災害対策の訓練：大阪でDBを戻し、RTOを測る

## このページでできるようになること

- 東京が使えない前提で、大阪のコピーからDBを戻せる
- 戻すときに渡す情報を、大阪のものに組み替えられる
- 戻したデータが正しいことを、行数とハッシュで確かめられる
- 訓練の各段階の時間を測り、手順書のRTOと比べられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/14-dr/02-backup/db/journaldb.py` | 02で使ったもの（つなぐ・要約を出す） |
| `aws/14-dr/03-drill/drill/expected.json` | 02で保存した要約（行数とハッシュ） |
| `aws/14-dr/03-drill/infra/` | 自分で作る（`CA01-DR-003-H1`） |
| `aws/14-dr/03-drill/drill/drill.py` | 自分で作る（`CA01-DR-003-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約5円。大阪のRDS（db.t4g.micro）は1時間$0.025 |
| かかる時間 | 書くのに約1時間、訓練に約20分 |
| 必要なもの | 02で作ったもの（大阪のボールトのコピーと、AWS Backupのロール） |
| 作るもの | 大阪のVPC・サブネットグループ・セキュリティグループ。DBは訓練のときにコピーから作る |

!!! mydiagram "今回作るアーキテクチャ"

    14章の最初のレッスンで描いた自分の構成図（`aws/14-dr/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回は、図の大阪の側で DB を戻す訓練をします。大阪に VPC とサブネットを作ってから戻します
    - 戻すのにかかった時間を、図の大阪の側に書きこもう

## 案件の場面

!!! case "本当に戻せますか"

    **代表 伊呂波さん：** お客さまに「東京で地震があっても、1営業日で再開します」と言ってよいですか。
    **先輩 真壁さん：** 言う前に、一度やってみましょう。東京のものは何も使わずに、大阪だけで戻せるかを確かめます。

## まずイメージをつかもう

```mermaid
sequenceDiagram
  participant Y as あなた（drill.py）
  participant B as AWS Backup（大阪）
  participant R as RDS（大阪）
  participant S as Secrets Manager（大阪）
  Y->>B: いちばん新しいコピーを選ぶ
  Y->>B: 大阪の情報に組み替えて、戻す
  B->>R: 新しい DB を作る（約9分）
  Y->>R: パスワードを作り直させる
  R->>S: 新しいパスワード
  Y->>R: つないで、行数とハッシュを比べる
```

## 仕組みを知ろう

### 1. 東京のものを使わない

訓練は、東京のリージョンが使えない前提で行います。

| 東京にあるもの | 大阪では |
|---|---|
| VPC・サブネット・セキュリティグループ | Terraformで、大阪に受け皿を先に作っておく（無料） |
| DBのパスワード（Secrets Manager） | 戻したあと、大阪で作り直させる |
| Terraformの状態ファイル | 本番では、大阪でも読める場所に置く |

### 2. 戻すときの情報を組み替える

AWS Backupは、コピーに「戻すときの情報」（`get-recovery-point-restore-metadata`）を付けています。そのまま渡すと、東京のゾーンやサブネットグループを指してしまいます。試すと、次の2つで失敗しました。

```text
Unrecognized key : Restore Metadata has unknown keys DBSnapshotIdentifier
DBName must be null when Restoring for this Engine.
```

`InformationalOnly:`で始まるもの、`aws:backup:`で始まるもの、`DBSnapshotIdentifier`・`DBName`・`AvailabilityZone`を外します。サブネットグループとセキュリティグループは、大阪のものに替えます。

### 3. 戻したデータを確かめる

DBが動いただけでは、戻せたとは言えません。02で取った要約（行数と、中身から作ったハッシュ）と比べます。同じなら、バックアップを取ったときのデータが、そのまま戻っています。

### 4. 時間を段階ごとに測る

RTOは、合計だけでなく、どこに時間がかかったかを残します。次に短くするところが分かります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆DR訓練 | 災害が起きたつもりで、実際に戻してみる練習 |
| ☆復元 | バックアップから、新しいリソースを作ること |
| ☆ハッシュ | データから計算した短い値。データが1文字でも違うと、値が変わる |

## 自分で書いてみよう　`CA01-DR-003-H1`

**作るファイル：** `aws/14-dr/03-drill/infra/`

<!-- design:aws/14-dr/03-drill/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（aws）、`providers.tf`（大阪だけ。既定のタグ`lesson = "14-dr"`）
    - `backend.tf`（キー`14-dr/drill.tfstate`）、`variables.tf`（名前の頭、`my_ip`）
2. `network.tf`：
    - VPC `10.31.0.0/16`（東京と重ならない）、2つのゾーンのサブネット、インターネットゲートウェイ
    - サブネットグループ`uitho-iroha-dr`
    - セキュリティグループ：5432番を`${var.my_ip}/32`からだけ
    - DBは作らない（訓練でコピーから作る）
3. `outputs.tf`：サブネットグループの名前と、セキュリティグループのID。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DR-003-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`drill/drill.py`に、大阪にコピーしたバックアップから、本当にデータベースを戻せるかを試す訓練のプログラムを書きます。

- `restore_metadata`：戻すための情報から、いらないものを外し、名前やネットワークを替える
- `run`：いちばん新しいコピーを戻し、つないで、データが元と同じかを比べる
- `timeline`：どこまでに何分かかったかを並べる

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | 辞書から、いらないキーを外す | `restore_metadata` |
| 2 | いちばん新しいものを選ぶ：max の key | `run`で、いちばん新しいコピーを選ぶ |
| 3 | やめるときのメッセージ：raise SystemExit | `run`で、戻せるものがないときに止める |
| 4 | 何回か試して、だめなら：for … else | `run`で、戻したデータベースにつながるまで試す |
| 5 | AWS BackupとRDSの呼び出し | `run`と`--cleanup` |

`drill.py`を書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. 辞書から、いらないキーを外す

**目的：** AWS Backupから受け取る「戻すための情報」には、そのまま渡すと失敗するキーが入っています。`restore_metadata`は、それを外してから、新しい名前などを入れます。

`{k: v for k, v in 辞書.items() if 条件}`（中級で学んだ、辞書を作るfor式）で、条件に合うキーだけを残します。`辞書.pop(キー, None)`は、そのキーを取り除きます（`None`を渡すと、ないキーでもエラーにならない）。

```pycon
>>> meta = {"InformationalOnly:Size": "20", "aws:backup:request-id": "x", "DBName": "journal", "Engine": "postgres", "MultiAZ": "false"}
>>> out = {k: v for k, v in meta.items() if not k.startswith("InformationalOnly:") and not k.startswith("aws:backup:")}
>>> out
{'DBName': 'journal', 'Engine': 'postgres', 'MultiAZ': 'false'}
>>> for key in ("DBSnapshotIdentifier", "DBName", "AvailabilityZone"):
...     out.pop(key, None)
...
'journal'
>>> out
{'Engine': 'postgres', 'MultiAZ': 'false'}
```

`pop`は、取り除いた値を返すので、対話モードでは`'journal'`が表示されました。

### 2. いちばん新しいものを選ぶ：max の key

**目的：** `run`は、大阪のコピーの中から、作られた時刻がいちばん新しいものを選んで戻します。

`max(リスト, key=関数)`は、関数の値がいちばん大きいものを、そのまま返します（関数の値ではなく、元の要素）。

```pycon
>>> points = [{"Arn": "a", "Status": "COMPLETED", "CreationDate": 1}, {"Arn": "b", "Status": "COMPLETED", "CreationDate": 3}, {"Arn": "c", "Status": "RUNNING", "CreationDate": 5}]
>>> max((p for p in points if p["Status"] == "COMPLETED"), key=lambda p: p["CreationDate"])["Arn"]
'b'
```

`(… for … if …)`は、リストを作らずに1つずつ渡す書き方（ジェネレーター式）です。`max`や`sum`に、そのまま渡せます。

### 3. やめるときのメッセージ：raise SystemExit

**目的：** コピーが1つもないときは、訓練を続けられません。理由を表示して、プログラムを止めます。

`raise SystemExit("メッセージ")`は、プログラムを終わらせます。メッセージは画面（エラーの出力）に出て、終了コードは1になります。`sys.exit("メッセージ")`と同じです。

### 4. 何回か試して、だめなら：for … else

**目的：** 戻したばかりのデータベースは、すぐにはつながりません。`run`は何回か試し、一度もつながらなかったときだけ、失敗にします。

`for`の後ろの`else`は、`break`せずに最後まで回り終わったときだけ動きます。「10回試して、一度もつながらなかったら」を書けます。

```pycon
>>> for n in range(3):
...     if n == 1:
...         print("つながった")
...         break
... else:
...     print("つなげなかった")
...
つながった
>>> for n in range(3):
...     if n == 9:
...         break
... else:
...     print("つなげなかった")
...
つなげなかった
```

### 5. AWS BackupとRDSの呼び出し

**目的：** `run`は、戻す作業を始めて、終わるまで待ち、`--cleanup`は訓練で作ったデータベースを消します。どの呼び出しを使うかを先に見ておきます。

| 呼び出し | すること・返ってくるもの |
|---|---|
| `backup.get_recovery_point_restore_metadata(BackupVaultName, RecoveryPointArn)` | `["RestoreMetadata"]`：戻すための情報の辞書（値はどれも文字列） |
| `backup.start_restore_job(RecoveryPointArn, IamRoleArn, Metadata=辞書, ResourceType="RDS")` | 戻す作業を始める。`["RestoreJobId"]` |
| `backup.describe_restore_job(RestoreJobId)` | `["Status"]`：`COMPLETED`・`FAILED`・`ABORTED`のどれかになるまで待つ。失敗の理由は`["StatusMessage"]` |
| `rds.modify_db_instance(DBInstanceIdentifier, ManageMasterUserPassword=True, ApplyImmediately=True)` | パスワードを、RDSにSecrets Managerで作り直させる |
| `rds.describe_db_instances(DBInstanceIdentifier)` | `["DBInstances"][0]`：`"DBInstanceStatus"`（`available`で使える）、`"MasterUserSecret"`（`"SecretArn"`・`"SecretStatus"`）、`"Endpoint"`の`"Address"` |
| `rds.delete_db_instance(DBInstanceIdentifier, SkipFinalSnapshot=True, DeleteAutomatedBackups=True)` | 最後のスナップショットを取らずに消す（訓練のDBだけ） |

待つところは、`wait(lambda: 条件)`のように、「調べる関数」を渡して、`True`になるまで呼び直します。

試し終わったら、`exit()`で対話モードを終わります。

## 訓練のプログラム　`CA01-DR-003-H2`

**作るファイル：** `aws/14-dr/03-drill/drill/drill.py`

<!-- design:aws/14-dr/03-drill/drill/drill.py -->
**`drill.py`の設計**

1. `restore_metadata(meta, identifier, subnet_group, security_groups)`：戻すための情報を作る。
    - `InformationalOnly:`・`aws:backup:`で始まるものと、`DBSnapshotIdentifier`・`DBName`・`AvailabilityZone`を外す
    - `DBInstanceIdentifier`・`DBSubnetGroupName`を替え、`VpcSecurityGroupIds`はJSONの文字列にする
2. `compare(expected, actual)`：`rows`と`sha256_16`のうち、違う項目の名前のリスト。
3. `timeline(marks)`：`[(名前, 時刻)]`から、始まりからの分（小数1桁）のリスト。
4. `run`：大阪のいちばん新しいコピーを戻す → 大阪でパスワードを作り直させる → つないで要約を比べる。結果をJSONで出す。
5. `--cleanup`：訓練で作ったDBを消す。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DR-003-H2
```

## 使って確かめよう

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/14-dr/03-drill/infra
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply -var my_ip=$MYIP         # 9個

cd ../drill
cp ../../02-backup/db/global-bundle.pem .
python drill.py --role-arn $(cd ../../02-backup/infra && terraform output -raw backup_role_arn) \
  --security-group $(cd ../infra && terraform output -raw security_group)
```

```text
{"timeline_minutes": [["start", 0.0], ["restored", 8.7], ["password_reset", 10.1], ["verified", 10.1]],
 "rto_minutes": 10.1, "actual": {"rows": 2000, "sha256_16": "6c6513086e85a1e4", ...}, "diff": []}
```

- 大阪のコピーから、約9分でDBができました
- パスワードの作り直しに約1分半かかりました
- 行数とハッシュが、02で取った要約と同じでした（`diff`が空）

手順書では、DBを戻すのに40分を見ていました。実際は約10分でした。ただし、アプリを作る・DNSを切り替えるところは、まだ測っていません。手順書の`drills`に、測った分と、測っていないことを書き残します。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Unrecognized key` | 戻すときに渡せない情報を外したか |
| `DBName must be null` | `DBName`を外したか |
| 戻したDBにつながらない | 大阪のセキュリティグループの`my_ip`。パスワードを作り直したあと、少し待つ |
| `diff`に`rows`が出る | 02で要約を保存したのが、バックアップを取る前か後か |

!!! question "考えてみよう　`CA01-DR-003-Q1`"

    訓練のRTOは約10分でしたが、手順書の災害の合計は205分です。

    - 残りの時間がかかるのは、どの手順ですか。
    - いちばん短くできるのはどこですか。何をすれば短くなりますか。

!!! question "考えてみよう　`CA01-DR-003-Q2`"

    訓練で戻したデータは、02でバックアップを取った時点のものでした。本当の災害のときに失うデータは、どのくらいになりますか。どう説明しますか。

## Claudeと答え合わせしよう

```text
CA01-DR-003-H2
drill.py を見て、アプリの切り替えまで含めた訓練にするには、何を足せばよいか、一緒に考えてください。
```

!!! essential "ここが大事"

    - 訓練は、東京のものを何も使わない前提で行う
    - 戻すときの情報は、そのまま渡せない。大阪のものに組み替える
    - 動いたかではなく、データが同じかを確かめる
    - 段階ごとに時間を測り、手順書と比べる

## 片付け

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/14-dr/03-drill/drill
python drill.py --cleanup                # 約3分半で消える
aws rds wait db-instance-deleted --db-instance-identifier uitho-iroha-drill --region ap-northeast-3
cd ../infra && terraform destroy -var my_ip=$MYIP
cd ../../02-backup/infra && terraform destroy -var my_ip=$MYIP
```

大阪で作り直させたパスワードのシークレットは、DBを消すと一緒に消えました。

これで14章は終わりです。タグ`project=uitho-cloud`で、残っているものがないか確かめます。

!!! next "次の章"

    次は、費用の最適化です。請求を読み、タグで配り、無駄を見つけて減らします。
