---
id: CA01-DR-002
title: バックアップを作る：AWS Backup・大阪へのコピー・消せない保存
level: クラウド
area: 災害対策
required: true
time_min: 180
cost: 約10円（RDS を1時間ほど・バックアップと大阪へのコピー。ボールトロックの料金はかからない）
clouds: [aws]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "AWS Backup：Creating a backup copy across AWS Regions"
    url: "https://docs.aws.amazon.com/aws-backup/latest/devguide/cross-region-backup.html"
  - title: "AWS Backup Vault Lock"
    url: "https://docs.aws.amazon.com/aws-backup/latest/devguide/vault-lock.html"
  - title: "S3 Object Lock"
    url: "https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html"
  - title: "Restoring a DB instance to a specified time（RDS の PITR）"
    url: "https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html"
  - title: "Amazon RDS for PostgreSQL pricing"
    url: "https://aws.amazon.com/rds/postgresql/pricing/"
---

# バックアップを作る：AWS Backup・大阪へのコピー・消せない保存

## このページでできるようになること

- RDSの自動バックアップ（PITR）と、AWS Backupの計画を作れる
- バックアップを大阪のボールトへコピーし、ボールトロックで消せなくできる
- S3 Object Lockで、証憑を上書きも削除もできなくできる
- バックアップが決めたとおりに取れているかを、プログラムで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `aws/14-dr/02-backup/db/journaldb.py`・`seed.py` | 最初からある（練習のデータを入れる） |
| `aws/14-dr/02-backup/infra/` | 自分で作る（`CA01-DR-002-H1`） |
| `aws/14-dr/02-backup/backup/backup_audit.py` | 自分で作る（`CA01-DR-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約10円。RDS（db.t4g.micro）は1時間$0.025、大阪への転送は1GBあたり$0.09 |
| かかる時間 | 書くのに約1時間半、確かめるのに約40分（RDSを作るのに約8分） |
| 必要なもの | AWS CLI・Terraform・Python（`pg8000`。`requirements.txt`に入っている） |
| 作るもの | VPC、RDS、AWS Backupのボールト2つ（東京・大阪）と計画、IAMロール、S3バケット。タグ`project=uitho-cloud` |

!!! warning "コンプライアンスモードは使わない"

    ボールトロックとObject Lockのコンプライアンスモードは、期限まで、だれにも消せません。練習で使うと、料金がかかり続けても消せなくなります。このレッスンでは、ガバナンスモードだけを使います。

!!! mydiagram "今回作るアーキテクチャ"

    14章の最初のレッスンで描いた自分の構成図（`aws/14-dr/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（RDS・AWS Backup の計画・東京と大阪のボールト・S3）です
    - 図の大阪のボールトに、どのモードでロックしたかを書きこもう

## 案件の場面

!!! case "設計のとおりに作ろう"

    **開発リーダー 中津さん：** 大阪にコピーするのは分かりました。でも、乗っ取られたら、大阪のコピーも消されませんか。
    **先輩 真壁さん：** だから、大阪のボールトにロックをかける。管理者が消そうとしても、断られることを確かめよう。

## まずイメージをつかもう

```mermaid
flowchart LR
  subgraph TK["東京"]
    DB["RDS<br>backup = daily"] -->|"計画：毎日3時"| VT["ボールト（東京）"]
    S3["証憑のバケット<br>Object Lock"]
  end
  subgraph OS["大阪"]
    VO["ボールト（大阪）<br>ボールトロック"]
  end
  VT -->|"コピー"| VO
  DEL["管理者が消そうとする"] -.->|"断られる"| VO
  DEL -.->|"断られる"| S3
```

## 仕組みを知ろう

### 1. 2種類のバックアップ

| バックアップ | 何をするか | 使い道 |
|---|---|---|
| RDSの自動バックアップ | 1日1回のスナップショットと、5分ごとの変更の記録 | 操作ミス。保持の期間の好きな時刻に戻す（PITR） |
| AWS Backup | 計画に従って取り、別のボールトやリージョンへコピーする | 災害・乗っ取り。大阪のロックしたボールトに置く |

AWS Backupの計画は、タグで対象を選びます。このレッスンでは、`backup = daily`のタグが付いたものを選びます。新しいDBにタグを付けるだけで、計画の対象になります。

### 2. ボールトロック

ボールトロックは、ボールトの中の復旧ポイントを、決めた最短の日数（`min_retention_days`）のあいだ消せなくします。

- `changeable_for_days`を書かない：ガバナンスモード。権限のある人は、ロックを外せる
- `changeable_for_days`を書く：コンプライアンスモード。その日数（最短3日）が過ぎると、だれにも外せない

### 3. S3 Object Lock

Object Lockは、バケットを作るときにしか有効にできません。有効にすると、バージョン管理も有効になります。既定の保持（`default_retention`）を決めると、新しく入れたバージョンが、その期間のあいだ守られます。

### 4. パスワードをファイルに書かない

`manage_master_user_password = true`にすると、RDSがパスワードを作り、Secrets Managerに置きます。`seed.py`は、Secrets Managerからパスワードを読みます。画面やファイルには出ません。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆AWS Backup | AWSのいろいろなサービスのバックアップを、計画に従って取り、コピーし、消すサービス |
| ☆ボールト | AWS Backupの復旧ポイントを入れておく場所 |
| ☆復旧ポイント | 戻すときに使う、ある時点のバックアップ |
| ☆削除マーカー | バージョン管理しているバケットで、ふつうに消したときにできる印。元のバージョンは残る |

## 自分で書いてみよう　`CA01-DR-002-H1`

**作るファイル：** `aws/14-dr/02-backup/infra/`

<!-- design:aws/14-dr/02-backup/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（aws・random）、`providers.tf`（東京と、`alias = "osaka"`の大阪。既定のタグ`lesson = "14-dr"`）
    - `backend.tf`（キー`14-dr/backup.tfstate`）
    - `variables.tf`：名前の頭`uitho-iroha`、`my_ip`、`lock_min_days`（1）、`receipts_lock_days`（1）
2. `db.tf`：
    - VPC `10.30.0.0/16`、2つのゾーンのサブネット、インターネットゲートウェイ、サブネットグループ
    - セキュリティグループ：5432番を`${var.my_ip}/32`からだけ
    - RDS：PostgreSQL 18、db.t4g.micro、20GB、暗号化。タグ`backup = "daily"`
    - `manage_master_user_password = true`・`publicly_accessible = true`・`backup_retention_period = 7`
3. `backup.tf`：
    - ボールト：東京と大阪（`force_destroy = true`）。大阪にボールトロック（`min_retention_days`と`max_retention_days`。`changeable_for_days`は書かない）
    - 計画：毎日3時（日本時間）に東京のボールトへ。35日で消す。`copy_action`で大阪のボールトへ
    - AWS Backupのロール（取る・戻すの2つの管理ポリシー）と、タグ`backup = daily`で選ぶ`selection_tag`
4. `receipts.tf`：`object_lock_enabled = true`のバケット、公開のブロック、既定の保持（GOVERNANCE、`receipts_lock_days`日）。
5. `outputs.tf`：DBのARN・エンドポイント・パスワードのシークレットのARN、ボールト、ロール、バケット。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DR-002-H1
```

## 設計で使うPythonの書き方を小さく試そう

**これから何をするか：** このあと`backup/backup_audit.py`に、データベースのバックアップが、決めたとおりに取られているかを確かめるプログラムを書きます。

- `latest`：完了したバックアップ（復旧ポイント）のうち、いちばん新しい時刻を返す
- `audit`：東京と大阪のバックアップが新しいか、ボールトとバケットのロックがかかっているかを調べ、問題を並べる
- `fetch`：AWS Backupなどを呼んで、調べる材料を集める

| 順 | 試すこと | 設計のどこで使うか |
|---|---|---|
| 1 | いちばん新しい時刻と、どれだけ前か | `latest`と、`audit`で決めた時間（RPO）より古くないかを調べる |
| 2 | 深い場所の値を、なくても安全に読む | `audit`で、ボールトとバケットのロックの設定を読む |
| 3 | AWS Backupの呼び出し | `fetch` |

`backup_audit.py`を書く前に、新しく使う書き方を、手元で小さく試します。

```bash
cd ~/ultimate-it-hands-on-cloud
source .venv/bin/activate
python
```

### 1. いちばん新しい時刻と、どれだけ前か

**目的：** `audit`は、いちばん新しいバックアップが、許せる時間（RPO）より前のものなら問題にします。そのために、いちばん新しい時刻と、今からどれだけ前かを求めます。

`max(リスト)`は、日時のリストなら、いちばん新しい日時を返します。空のリストに`max`を使うとエラーになるので、`if done else None`で先に分けます。日時どうしの引き算は`timedelta`（長さ）になり、`timedelta(minutes=1440)`のような長さと比べられます。`.total_seconds()`で秒の数にできます。

```pycon
>>> from datetime import datetime, timedelta, timezone
>>> points = [
...     {"Status": "COMPLETED", "CreationDate": datetime(2026, 5, 1, 3, 0, tzinfo=timezone.utc)},
...     {"Status": "COMPLETED", "CreationDate": datetime(2026, 5, 2, 3, 0, tzinfo=timezone.utc)},
...     {"Status": "RUNNING", "CreationDate": datetime(2026, 5, 3, 3, 0, tzinfo=timezone.utc)},
... ]
>>> done = [p["CreationDate"] for p in points if p.get("Status") == "COMPLETED"]
>>> last = max(done) if done else None
>>> last
datetime.datetime(2026, 5, 2, 3, 0, tzinfo=datetime.timezone.utc)
>>> now = datetime(2026, 5, 3, 5, 0, tzinfo=timezone.utc)
>>> now - last
datetime.timedelta(days=1, seconds=7200)
>>> now - last > timedelta(minutes=1440)
True
>>> int((now - last).total_seconds() // 60)
1560
```

### 2. 深い場所の値を、なくても安全に読む

**目的：** ロックを設定していないと、返事の辞書に、そのキーがまるごとありません。`audit`は、キーがなくてもエラーで止まらず、「ロックがない」と判断します。

返事の辞書は、設定がないとき、途中のキーがありません。`辞書.get(キー, {})`のように「なければ空の辞書」を返すと、続けて`.get`できます。`(lock or {})`は、`lock`が`None`なら空の辞書にします。

```pycon
>>> lock = {"ObjectLockConfiguration": {"ObjectLockEnabled": "Enabled", "Rule": {"DefaultRetention": {"Mode": "GOVERNANCE", "Days": 30}}}}
>>> ((lock or {}).get("ObjectLockConfiguration") or {}).get("Rule", {}).get("DefaultRetention")
{'Mode': 'GOVERNANCE', 'Days': 30}
>>> lock = None
>>> ((lock or {}).get("ObjectLockConfiguration") or {}).get("Rule", {}).get("DefaultRetention")
```

2つ目は、エラーにならず、`None`（何も表示されない）が返りました。

### 3. AWS Backupの呼び出し

**目的：** `fetch`は、東京と大阪の復旧ポイントと、ボールトの設定を読みます。どの呼び出しで、何が返るかを先に見ておきます。

| 呼び出し | 返ってくるもの |
|---|---|
| `boto3.client("backup").list_recovery_points_by_backup_vault(BackupVaultName=…, ByResourceArn=DBのARN)` | `["RecoveryPoints"]`：復旧ポイントのリスト。1つずつ`"Status"`（`COMPLETED`など）と`"CreationDate"`（時間帯つきの日時） |
| `describe_backup_vault(BackupVaultName=…)` | ボールトの情報。`"Locked"`が`True`なら、ロックがかかっている |
| `boto3.client("s3").get_object_lock_configuration(Bucket=…)` | `{"ObjectLockConfiguration": {"Rule": {"DefaultRetention": {…}}}}`。Object Lockのないバケットでは、`ClientError`になる |

東京と大阪で、`region_name`の違うクライアントを2つ作ります。クライアントは、作ったときのリージョンにだけ話しかけます。

試し終わったら、`exit()`で対話モードを終わります。

## バックアップを確かめるプログラム　`CA01-DR-002-H2`

**作るファイル：** `aws/14-dr/02-backup/backup/backup_audit.py`

<!-- design:aws/14-dr/02-backup/backup/backup_audit.py -->
**`backup_audit.py`の設計**

1. `latest(points)`：`Status`が`COMPLETED`の復旧ポイントのうち、いちばん新しい`CreationDate`。なければ`None`。
2. `audit(primary, copies, vault, lock, now, rpo_minutes)`：問題を`(種類, 説明)`のリストで返す。
    - 東京：`NO_BACKUP`（ない）・`STALE`（RPOより古い）
    - 大阪：`NO_COPY`・`STALE_COPY`
    - `VAULT_NOT_LOCKED`（`vault["Locked"]`が偽）・`BUCKET_NOT_LOCKED`（既定の保持がない）
3. `fetch(...)`：boto3で、東京と大阪の復旧ポイント（`ByResourceArn`でDBのものだけ）、大阪のボールト、バケットのObject Lockの設定を集める。
4. `main`：結果をJSONで出す。問題があれば終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CA01-DR-002-H2
```

## 使って確かめよう

### 1. 作って、練習のデータを入れる

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/14-dr/02-backup/infra
MYIP=$(curl -s https://checkip.amazonaws.com)
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply -var my_ip=$MYIP        # 約8分・22個

cd ../db
curl -so global-bundle.pem https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem
python seed.py --host $(cd ../infra && terraform output -raw db_endpoint) \
  --secret $(cd ../infra && terraform output -raw db_secret_arn)
```

```text
{"rows": 2000, "sha256_16": "6c6513086e85a1e4", "last_created_at": "..."}
```

`global-bundle.pem`は、RDSの証明書を確かめるためのCAの証明書です。この要約（行数とハッシュ）は、レッスン03で戻したデータと比べます。`../../03-drill/drill/expected.json`に保存しておきます。

```bash
python seed.py --host ... --secret ... --summary-only > ../../03-drill/drill/expected.json
```

### 2. その場でバックアップを取り、大阪へコピーする

計画は毎日3時に動きます。待たずに確かめるため、その場で取ります。

```bash title="一般形"
aws backup start-backup-job --backup-vault-name 保管庫 --resource-arn 対象のARN --iam-role-arn 役割のARN   # その場でバックアップを取る
aws backup describe-backup-job --backup-job-id ジョブのID   # ジョブの状態
aws backup start-copy-job --recovery-point-arn 復元点のARN --source-backup-vault-name 保管庫 --destination-backup-vault-arn 写し先の保管庫のARN --iam-role-arn 役割のARN   # 別の保管庫へ写す
```

```bash
cd ../infra
JOB=$(aws backup start-backup-job --backup-vault-name $(terraform output -raw tokyo_vault) \
  --resource-arn $(terraform output -raw db_arn) --iam-role-arn $(terraform output -raw backup_role_arn) \
  --lifecycle DeleteAfterDays=7 --query BackupJobId --output text)
aws backup describe-backup-job --backup-job-id $JOB --query State    # COMPLETED まで待つ（約4分半）

RP=$(aws backup describe-backup-job --backup-job-id $JOB --query RecoveryPointArn --output text)
aws backup start-copy-job --recovery-point-arn $RP --source-backup-vault-name $(terraform output -raw tokyo_vault) \
  --destination-backup-vault-arn $(terraform output -raw osaka_vault_arn) \
  --iam-role-arn $(terraform output -raw backup_role_arn) --lifecycle DeleteAfterDays=7   # 約3分半
```

### 3. 大阪のコピーを消してみる

```bash
ORP=$(aws backup list-recovery-points-by-backup-vault --backup-vault-name uitho-iroha-osaka \
  --region ap-northeast-3 --query "RecoveryPoints[0].RecoveryPointArn" --output text)
aws backup delete-recovery-point --backup-vault-name uitho-iroha-osaka --recovery-point-arn $ORP --region ap-northeast-3
```

```text
An error occurred (InvalidRequestException) when calling the DeleteRecoveryPoint operation:
RecoveryPoint cannot be deleted or updated (Backup vault configured with Lock)
```

管理者の権限でも、断られました。

### 4. 証憑を消してみる

```bash
B=$(terraform output -raw receipts_bucket)
echo "receipt-2027-0001 amount=3300" > r.txt
V1=$(aws s3api put-object --bucket $B --key 2027/r-0001.txt --body r.txt --query VersionId --output text)
aws s3api delete-object --bucket $B --key 2027/r-0001.txt                     # 削除マーカーができる
aws s3api delete-object --bucket $B --key 2027/r-0001.txt --version-id $V1    # AccessDenied
```

| 試したこと | 結果 |
|---|---|
| バージョンを決めずに消す | 削除マーカーができただけ。元のバージョンは残った |
| バージョンを決めて消す | `AccessDenied`（object protected by object lock） |
| 上書きする | 新しいバージョンができ、古いバージョンも残った |
| 保持の期限を縮める | `AccessDenied` |
| `--bypass-governance-retention`を付けて消す | 消せた（管理者は、ガバナンスモードを外す権限を持つ） |

最後の行が、ガバナンスモードの弱いところです。本番の証憑は、コンプライアンスモードにします。

### 5. プログラムで確かめる

```bash
cd ../backup
python backup_audit.py --db-arn $(cd ../infra && terraform output -raw db_arn) \
  --tokyo-vault uitho-iroha-tokyo --osaka-vault uitho-iroha-osaka \
  --bucket $(cd ../infra && terraform output -raw receipts_bucket)
```

```text
{"tokyo_points": 1, "osaka_points": 1, "osaka_locked": true, "issues": []}
```

`--rpo-minutes 5`にすると、`STALE`と`STALE_COPY`が出ました。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `seed.py`がつながらない | セキュリティグループの`my_ip`が、いまのIPアドレスか。`global-bundle.pem`があるか |
| コピーが失敗する | 大阪のボールトのARNと、ロールに取る・戻すの管理ポリシーが付いているか |
| `delete-recovery-point`が通ってしまう | 大阪のボールトにロックがあるか（`describe-backup-vault`の`Locked`） |
| `terraform destroy`でバケットが消えない | ガバナンスモードの保持が残っている。管理者で`--bypass-governance-retention`を付けて消す |

!!! question "考えてみよう　`CA01-DR-002-Q1`"

    大阪のボールトを、本番でコンプライアンスモードにするとします。

    - `min_retention_days`と`changeable_for_days`を、それぞれ何日にしますか。
    - コピーの保持（`delete_after`）を、`min_retention_days`より短くすると、どうなると思いますか。

!!! question "考えてみよう　`CA01-DR-002-Q2`"

    乗っ取った人が、大阪のボールトのロックは外せないので、代わりにAWS Backupの計画を消したとします。何が起きますか。どうやって気づきますか。

## Claudeと答え合わせしよう

```text
CA01-DR-002-H1
infra/backup.tf を見て、本番で使うときに変えるところを、理由と一緒に挙げてください。
```

!!! essential "ここが大事"

    - 操作ミスにはRDSのPITR、災害と乗っ取りにはAWS Backupの大阪へのコピー
    - 大阪のボールトにロックをかけると、管理者でも消せない
    - Object Lockは作るときに有効にする。ガバナンスモードは、権限のある人なら外せる
    - バックアップが取れているかは、プログラムで毎日確かめる

## 片付け

レッスン03で、大阪のコピーから戻す訓練をします。続けて進めるなら、まだ消しません。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/aws/14-dr/02-backup/infra
terraform destroy -var my_ip=$MYIP      # 約2分
aws backup list-backup-vaults --region ap-northeast-3 --query "BackupVaultList[].BackupVaultName"   # 空なら消えた
```

ガバナンスモードのロックなので、`terraform destroy`で、ロック・復旧ポイント・ボールトの順に消えました。

!!! next "次のレッスン"

    次は、東京が使えない前提で、大阪のコピーからDBを戻し、RTOを測ります。
