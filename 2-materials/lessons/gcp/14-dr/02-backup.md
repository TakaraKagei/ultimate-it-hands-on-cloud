---
id: CG01-DR-002
title: バックアップを作る：Cloud SQLのバックアップの置き場所・書き出し・保持ポリシー
level: クラウド
area: 災害対策
required: true
time_min: 180
cost: 約10円（Cloud SQL を1時間ほど・バックアップと書き出し）
clouds: [gcp]
env: [macOS, Linux, WSL2]
checked: 2026-12-25
sources:
  - title: "Cloud SQL backup options（保持の日数・置き場所）"
    url: "https://cloud.google.com/sql/docs/postgres/backup-recovery/backup-options"
  - title: "Cloud SQL：Export data（SQL の書き出し）"
    url: "https://cloud.google.com/sql/docs/postgres/import-export/import-export-sql"
  - title: "Cloud Storage Bucket Lock（保持ポリシー）"
    url: "https://cloud.google.com/storage/docs/bucket-lock"
  - title: "Cloud SQL pricing"
    url: "https://cloud.google.com/sql/pricing"
---

# バックアップを作る：Cloud SQLのバックアップの置き場所・書き出し・保持ポリシー

## このページでできるようになること

- Cloud SQLの自動バックアップとPITRを有効にし、バックアップの置き場所を大阪にできる
- DBを、保持ポリシーをかけた大阪のバケットに書き出せる
- 保持ポリシーで、証憑と書き出しを上書きも削除もできなくできる
- バックアップが決めたとおりに取れているかを、プログラムで確かめられる

## このレッスンで使うファイル

| ファイル・フォルダ | 使い方 |
|---|---|
| `gcp/14-dr/02-backup/db/journaldb.py`・`seed.py` | 最初からある（練習のデータを入れる） |
| `gcp/14-dr/02-backup/infra/` | 自分で作る（`CG01-DR-002-H1`） |
| `gcp/14-dr/02-backup/backup/backup_audit.py` | 自分で作る（`CG01-DR-002-H2`） |

## 作る前に

| 項目 | 内容 |
|---|---|
| 費用の目安 | 約10円。Cloud SQL（db-f1-micro）は東京で1時間$0.014、バックアップは1GBで月$0.104 |
| かかる時間 | 書くのに約1時間半、確かめるのに約40分（Cloud SQLを作るのに約12分） |
| 必要なもの | gcloud・Terraform・Python（`pg8000`。`requirements.txt`に入っている） |
| 作るもの | Cloud SQLのインスタンス、バケット2つ（東京の証憑・大阪の書き出し）。ラベル`project=uitho-cloud` |

!!! warning "保持ポリシーはロックしない"

    保持ポリシーをロックすると、取り消せません。すべてのオブジェクトの期間が過ぎるまで、バケットも消せなくなります。このレッスンでは、ロックしません。

!!! mydiagram "今回作るアーキテクチャ"

    14章の最初のレッスンで描いた自分の構成図（`gcp/14-dr/01-requirements/architecture.drawio`）を開いて、横に置こう。

    - 今回作るのは、図の全部（Cloud SQL・バックアップの置き場所・2つのバケット）です
    - 図の各バケットに、保持ポリシーの期間と、ロックしたかを書きこもう

## 案件の場面

!!! case "設計のとおりに作ろう"

    **開発リーダー 中津さん：** Cloud SQLのバックアップは、管理者なら消せるんですよね。乗っ取られたら、どうするんですか。
    **先輩 真壁さん：** 毎日、大阪のバケットに書き出す。そのバケットには保持ポリシーをかけて、管理者でも消せなくする。断られることを確かめよう。

## まずイメージをつかもう

```mermaid
flowchart LR
  subgraph TK["東京"]
    DB["Cloud SQL<br>PITR"]
    R["証憑のバケット<br>保持ポリシー"]
  end
  subgraph OS["大阪"]
    BK["バックアップ<br>（置き場所を大阪に）"]
    EX["書き出しのバケット<br>保持ポリシー"]
  end
  DB -->|"毎日 3:00"| BK
  DB -->|"書き出し<br>（書く権限だけ）"| EX
  DEL["管理者が消そうとする"] -.->|"403"| EX
  DEL -.->|"403"| R
```

## 仕組みを知ろう

### 1. 3種類のバックアップ

| バックアップ | 何をするか | 使い道 |
|---|---|---|
| PITR（ログ） | 変更の記録を残す。Enterpriseエディションは最大7日 | 操作ミス。決めた時刻のクローンを作る |
| 自動バックアップ | 1日1回。置き場所を決められる | 災害。大阪に置けば、東京が使えなくても戻せる |
| SQLの書き出し | DBの中身をファイルにして、バケットに置く | 乗っ取り。保持ポリシーのバケットに置けば、管理者でも消せない |

自動バックアップの置き場所（`location`）を決めないと、近くのマルチリージョンに置かれます。このレッスンでは、大阪（`asia-northeast2`）にします。

### 2. 保持ポリシー

保持ポリシーをかけたバケットでは、オブジェクトを入れてから決めた期間のあいだ、上書きも削除もできません。

- ロックしない：ポリシーそのものは、縮めたり外したりできる
- ロックする：外すことも縮めることもできない。延ばすことだけできる。ロックは取り消せない

### 3. 書く権限だけを与える

Cloud SQLが書き出すとき、書き出すのはインスタンスのサービスアカウントです。そのサービスアカウントには、`roles/storage.objectCreator`（オブジェクトを作る権限）だけを与えます。消す権限は与えません。

### 4. パスワードをファイルに書かない

Terraformの`random_password`でパスワードを作り、`sensitive`な出力にします。使うときだけ`terraform output -raw db_password`で環境変数に入れ、画面には出しません。パスワードは状態ファイルには残るので、状態ファイルのバケットの権限を絞ります。

### 覚えておく言葉

| 用語 | 意味 |
|---|---|
| ☆バックアップの置き場所 | Cloud SQLのバックアップを置くリージョン。決めないと、近くのマルチリージョン |
| ☆SQLの書き出し | DBの中身を、SQLのファイルとしてバケットに書き出すこと |
| ☆保持ポリシー | バケットのオブジェクトを、決めた期間のあいだ上書きも削除もできなくする仕組み |

## 自分で書いてみよう　`CG01-DR-002-H1`

**作るファイル：** `gcp/14-dr/02-backup/infra/`

<!-- design:gcp/14-dr/02-backup/infra/ -->
**`infra/`の設計**

1. 基本のファイル：
    - `versions.tf`（google・random）、`providers.tf`（東京、既定のラベル`lesson = "14-dr"`）
    - `backend.tf`（接頭辞`14-dr/backup`）
    - `variables.tf`：`project_id`、名前の頭`uitho-iroha`、`my_ip`、`retention_seconds`（86400）
2. `db.tf`：
    - `random_id`（3バイト）と`random_password`（24文字）
    - インスタンス：PostgreSQL 18、東京、db-f1-micro、Enterprise、`deletion_protection = false`。名前に`random_id`を付ける（消した名前は、しばらく使えない）
    - `backup_configuration`：有効、3:00（日本時間）、`location = "asia-northeast2"`、PITR、ログ7日、7つ残す
    - `ip_configuration`：`ssl_mode = "ENCRYPTED_ONLY"`、手元の`${var.my_ip}/32`だけ
    - データベース`journal`と利用者`iroha`（パスワードは`random_password`）
3. `storage.tf`：
    - 証憑のバケット（東京）と、書き出しのバケット（大阪、35日で消す）。どちらも保持ポリシー（`is_locked = false`）と`public_access_prevention = "enforced"`
    - 書き出しのバケットで、インスタンスのサービスアカウントに`roles/storage.objectCreator`
4. `outputs.tf`：インスタンスの名前・IPアドレス・パスワード（`sensitive`）・2つのバケット。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DR-002-H1
```

## バックアップを確かめるプログラム　`CG01-DR-002-H2`

**作るファイル：** `gcp/14-dr/02-backup/backup/backup_audit.py`

<!-- design:gcp/14-dr/02-backup/backup/backup_audit.py -->
**`backup_audit.py`の設計**

1. `parse_time(text)`：`2027-11-25T01:02:03.456Z`と`2027-11-25T01:02:03+0000`の両方を`datetime`にする。
2. `latest(backups, location=None)`：`status`が`SUCCESSFUL`のバックアップのうち、いちばん新しい`endTime`。`location`を決めたら、その場所のものだけ。
3. `audit(backups, config, exports, buckets, now, rpo_minutes)`：問題を`(種類, 説明)`のリストで返す。
    - `NO_PITR`・`BACKUP_LOCATION`（置き場所が大阪でない）
    - `NO_BACKUP`・`STALE`（大阪のバックアップ）、`NO_EXPORT`・`STALE_EXPORT`（書き出し）
    - `NO_RETENTION`（保持ポリシーのないバケット）
4. `fetch(...)`：`gcloud ... --format=json`で、バックアップ・インスタンスの設定・書き出し・バケットの保持ポリシーを集める。
5. `main`：結果をJSONで出す。問題があれば終了コード1。
<!-- /design -->

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace
python check.py CG01-DR-002-H2
```

## 使って確かめよう

### 1. 作って、練習のデータを入れる

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/14-dr/02-backup/infra
export GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)
MYIP=$(curl -s https://checkip.amazonaws.com)
terraform init -backend-config="bucket=状態を置くバケット"
terraform apply -var project_id=$(gcloud config get-value project) -var my_ip=$MYIP   # 約12分・8個

I=$(terraform output -raw instance)
cd ../db
gcloud sql instances describe $I --format="value(serverCaCert.cert)" > server-ca.pem
export DB_PASSWORD=$(cd ../infra && terraform output -raw db_password)
python seed.py --host $(cd ../infra && terraform output -raw db_ip)
python seed.py --host $(cd ../infra && terraform output -raw db_ip) --summary-only > ../../03-drill/drill/expected.json
```

```text
{"rows": 2000, "sha256_16": "6c6513086e85a1e4", "last_created_at": "..."}
```

!!! note "Python 3.13 からの、証明書の厳しい確かめ"

    `journaldb.connect`は、Cloud SQLでは`strict=False`でつなぎます。Cloud SQLのCAの証明書は、Python 3.13から既定になった厳しい確かめ（`VERIFY_X509_STRICT`）に通らず、`Missing Authority Key Identifier`で失敗したからです。CAが正しいかは、そのまま確かめます。違うCAの証明書を渡すと、つながりませんでした。

### 2. その場でバックアップを取る

自動バックアップは、作った直後に1回と、毎日3時に動きます。データを入れたあとのものを、その場で取ります。

```bash
gcloud sql backups create --instance $I --location asia-northeast2    # 約1分半
gcloud sql backups list --instance $I --format="table(type,status,location,endTime)"
```

```text
TYPE       STATUS      LOCATION         END_TIME
ON_DEMAND  SUCCESSFUL  asia-northeast2  ...
AUTOMATED  SUCCESSFUL  asia-northeast2  ...
```

作った直後の自動バックアップも、大阪に置かれていました。ただし、データを入れる前のものです。

### 3. 大阪のバケットに書き出し、消してみる

```bash
X=$(cd ../infra && terraform output -raw exports_bucket)
gcloud sql export sql $I gs://$X/journal-$(date +%F).sql.gz --database=journal    # 約20秒
gcloud storage rm gs://$X/journal-$(date +%F).sql.gz
```

```text
ERROR: HTTPError 403: Object '...' is subject to bucket's retention policy or object retention
and cannot be deleted or overwritten until ...
```

オーナーの権限でも、断られました。期限は、入れた時刻のちょうど1日後でした。

### 4. 証憑を消してみる

| 試したこと | 結果 |
|---|---|
| 証憑を入れる | 入れられた |
| 消す | 403（保持ポリシー） |
| 同じ名前で上書きする | 403。中身は最初のまま |

### 5. プログラムで確かめる

```bash
cd ../backup
python backup_audit.py --instance $I --receipts $(cd ../infra && terraform output -raw receipts_bucket) \
  --exports $(cd ../infra && terraform output -raw exports_bucket)
```

```text
{"backups": 2, "exports": 1, "issues": []}
```

`--rpo-minutes 1`にすると、`STALE`と`STALE_EXPORT`が出ました。

## よくあるつまずき

| 状況 | 確認すること |
|---|---|
| `Missing Authority Key Identifier` | `strict=False`でつないでいるか |
| `seed.py`がつながらない | `authorized_networks`の`my_ip`が、いまのIPアドレスか |
| 書き出しが権限で失敗する | インスタンスのサービスアカウントに`roles/storage.objectCreator`があるか |
| バックアップの置き場所が大阪でない | `backup_configuration`の`location`。手動のバックアップは`--location`を付ける |

!!! question "考えてみよう　`CG01-DR-002-Q1`"

    書き出しのバケットの保持ポリシーを、本番でロックするとします。

    - 保持の期間を何日にしますか。ライフサイクルで消す日数とは、どう合わせますか。
    - ロックする前に、何を確かめますか。

!!! question "考えてみよう　`CG01-DR-002-Q2`"

    乗っ取った人が、書き出しのバケットは消せないので、代わりに毎日の書き出しを止めたとします。何が起きますか。どうやって気づきますか。

## Claudeと答え合わせしよう

```text
CG01-DR-002-H1
infra/storage.tf を見て、本番で使うときに変えるところを、理由と一緒に挙げてください。
```

!!! essential "ここが大事"

    - 操作ミスにはPITR、災害には大阪に置いたバックアップ、乗っ取りには保持ポリシーのバケットへの書き出し
    - バックアップの置き場所は、決めないと近くのマルチリージョンになる
    - 書き出すサービスアカウントには、書く権限だけを与える
    - バックアップが取れているかは、プログラムで毎日確かめる

## 片付け

レッスン03で、大阪のバックアップから戻す訓練をします。続けて進めるなら、まだ消しません。

```bash
cd ~/ultimate-it-hands-on-cloud/1-workspace/gcp/14-dr/02-backup/infra
# 保持ポリシー（ロックしていない）を外してから消す
for b in $(terraform output -raw receipts_bucket) $(terraform output -raw exports_bucket); do
  gcloud storage buckets update gs://$b --clear-retention-period
done
terraform destroy -var project_id=$(gcloud config get-value project) -var my_ip=$MYIP
```

!!! next "次のレッスン"

    次は、東京が使えない前提で、大阪のバックアップからDBを戻し、RTOを測ります。
